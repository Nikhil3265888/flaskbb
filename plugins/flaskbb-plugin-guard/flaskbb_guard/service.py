"""ToxicityDetectionService: connects a classifier to FlaskBB.

It decides whether a post should be checked, scores it, and files a
toxicity report for moderators when the score reaches the threshold.
It never hides or deletes a post: a human moderator makes that decision.
It can also scan posts written before the plugin was installed (FR7).
"""

import logging
import secrets
from dataclasses import dataclass

import sqlalchemy as sa
from flaskbb.extensions import db
from flaskbb.forum.models import Post, Report
from flaskbb.settings import flaskbb_config
from flaskbb.user.models import GroupRole, User
from flaskbb.utils.populate import create_user

from .classifier import ToxicityClassifier, ToxicityResult
from .models import ToxicityScore

logger = logging.getLogger("flaskbb.guard")

BOT_USERNAME = "ToxicityBot"
BOT_EMAIL = "toxicity-bot@flaskbb-guard.invalid"
REPORT_PREFIX = "Toxicity Detection:"


@dataclass
class ScanSummary:
    """What a scan of existing posts found (FR7)."""

    checked: int = 0  # posts scored by the classifier
    skipped: int = 0  # posts by staff, which are exempt
    toxic: int = 0  # posts at or above the threshold
    reported: int = 0  # new reports created (always 0 in a dry run)


class ToxicityDetectionService:
    def __init__(self, classifier: ToxicityClassifier, config=None):
        self.classifier = classifier
        # the settings source can be swapped in tests; FlaskBB's settings by default
        self.config = config if config is not None else flaskbb_config

    # ---- settings -------------------------------------------------------
    @property
    def enabled(self) -> bool:
        return bool(self.config.get("GUARD_AUTOMOD_ENABLED", True))

    @property
    def threshold(self) -> float:
        """The admin setting is a whole percentage (50 means 0.50)."""
        return int(self.config.get("GUARD_AUTOMOD_THRESHOLD", 50)) / 100

    @property
    def exempt_staff(self) -> bool:
        return bool(self.config.get("GUARD_AUTOMOD_EXEMPT_STAFF", True))

    # ---- main entry point ----------------------------------------------
    def check_post(self, post: Post) -> ToxicityResult | None:
        """Score ``post`` and report it if needed. Returns None when skipped."""
        if not self.enabled:
            return None
        result, _ = self.process(post)
        return result

    def scan_posts(
        self, dry_run: bool = False, rescan: bool = False, limit: int | None = None
    ) -> ScanSummary:
        """Check posts that already exist, e.g. ones written before installation (FR7).

        By default only posts without a stored score are checked, so running the
        scan twice does not repeat work. ``dry_run`` scores posts but saves
        nothing and creates no reports. The scan is an explicit admin action,
        so it runs even when automatic detection is switched off.
        """
        query = sa.select(Post.id).order_by(Post.id)
        if not rescan:
            query = query.where(Post.id.not_in(sa.select(ToxicityScore.post_id)))
        if limit:
            query = query.limit(limit)
        # read the ids first: creating reports commits the session mid-scan
        post_ids = db.session.execute(query).scalars().all()

        summary = ScanSummary()
        for post_id in post_ids:
            result, reported = self.process(db.session.get(Post, post_id), dry_run=dry_run)
            if result is None:
                summary.skipped += 1
                continue
            summary.checked += 1
            summary.toxic += result.is_toxic(self.threshold)
            summary.reported += reported
        return summary

    def process(self, post: Post, dry_run: bool = False) -> tuple[ToxicityResult | None, bool]:
        """Score one post; unless ``dry_run``, store the score and report if toxic.

        Shared by live checking (check_post) and the scan command (scan_posts).
        Returns the result (None if the author is exempt) and whether a new
        report was created.
        """
        if self.exempt_staff and self.is_exempt(post.user):
            return None, False

        result = self.classifier.score(post.content or "")
        logger.info(
            "FlaskBB-Guard: post %s scored %.2f (%s) in %.1f ms",
            post.id,
            result.score,
            result.label,
            result.latency_ms,
        )

        if dry_run:
            return result, False

        self.save_score(post, result)

        if result.is_toxic(self.threshold) and not self.has_open_report(post):
            self.create_report(post, result)
            return result, True
        return result, False

    # ---- helpers --------------------------------------------------------
    @staticmethod
    def is_exempt(user: User | None) -> bool:
        """Moderators, super moderators and administrators are not checked."""
        if user is None or user.primary_group is None:
            return False
        return user.primary_group.role.rank >= GroupRole.MODERATOR.rank

    def save_score(self, post: Post, result: ToxicityResult) -> ToxicityScore:
        """Store every score, safe or toxic, for evaluation (FR8)."""
        return ToxicityScore(
            post_id=post.id,
            score=result.score,
            label=result.label,
            model_name=self.classifier.name,
            latency_ms=result.latency_ms,
        ).save()

    def has_open_report(self, post: Post) -> bool:
        """True if this feature already reported the post and nobody closed it."""
        bot = self.get_bot_user(create=False)
        if bot is None:
            return False
        query = sa.select(Report.id).where(
            Report.post_id == post.id,
            Report.reporter_id == bot.id,
            Report.zapped.is_(None),
        )
        return db.session.execute(query).first() is not None

    def create_report(self, post: Post, result: ToxicityResult) -> Report:
        reason = (
            f"{REPORT_PREFIX} {result.label} "
            f"({result.score:.0%}, {self.classifier.name} classifier)"
        )
        report = Report(reason=reason)
        report.save(post=post, user=self.get_bot_user())
        logger.info("FlaskBB-Guard: reported post %s (%s)", post.id, reason)
        return report

    @staticmethod
    def get_bot_user(create: bool = True) -> User | None:
        """The system account shown as the reporter of toxicity reports."""
        bot = db.session.execute(
            sa.select(User).filter_by(username=BOT_USERNAME)
        ).scalar_one_or_none()
        if bot is None and create:
            # random password: nobody can log in as the bot
            bot = create_user(BOT_USERNAME, secrets.token_urlsafe(32), BOT_EMAIL, "member")
        return bot
