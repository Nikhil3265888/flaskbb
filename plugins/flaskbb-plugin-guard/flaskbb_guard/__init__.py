"""FlaskBB-Guard: AI-based toxicity detection for FlaskBB."""

import logging
import os
import sys
import threading

import click
from flaskbb.settings import BoolSetting, flaskbb_config, IntSetting, SettingGroup
from pluggy import HookimplMarker

from .classifier import ai_available, KeywordClassifier, TransformerClassifier
from .service import ToxicityDetectionService

hookimpl = HookimplMarker("flaskbb")
logger = logging.getLogger("flaskbb.guard")


SETTINGS = SettingGroup(
    key="guard",
    name="FlaskBB-Guard (Toxicity Detection)",
    description="Settings for AI-based toxicity detection.",
    settings=(
        BoolSetting(
            key="AUTOMOD_ENABLED",
            value=True,
            name="Enable toxicity detection",
            description="Automatically check new and edited posts.",
        ),
        IntSetting(
            key="AUTOMOD_THRESHOLD",
            value=50,  # chosen from the evaluation: best recall/precision balance
            min=0,
            max=100,
            name="Report threshold (%)",
            description="Posts scoring at or above this percentage are reported to moderators.",
        ),
        BoolSetting(
            key="AUTOMOD_USE_AI",
            value=True,
            name="Use the AI model (toxic-bert)",
            description=(
                "Use the pre-trained AI model. If it is switched off or not installed, "
                "the keyword classifier is used."
            ),
        ),
        BoolSetting(
            key="AUTOMOD_EXEMPT_STAFF",
            value=True,
            name="Skip moderators and administrators",
            description="Do not check posts written by moderators and administrators.",
        ),
    ),
)

_service: ToxicityDetectionService | None = None


def get_service() -> ToxicityDetectionService:
    """Create the service once and reuse it, so the AI model is loaded only once.

    The AI classifier is used when the setting is on and the AI libraries are
    installed; otherwise the keyword classifier is the fallback.
    """
    global _service
    use_ai = bool(flaskbb_config.get("GUARD_AUTOMOD_USE_AI", True)) and ai_available()
    wanted = TransformerClassifier.name if use_ai else KeywordClassifier.name

    rebuild = _service is None or (
        getattr(_service, "auto_built", False) and _service.classifier.name != wanted
    )
    if rebuild:
        classifier = TransformerClassifier() if use_ai else KeywordClassifier()
        _service = ToxicityDetectionService(classifier)
        _service.auto_built = True
        logger.info("FlaskBB-Guard: using the %s classifier", classifier.name)
    return _service


def warm_up(app) -> threading.Thread:
    """Load the classifier in the background so the first post is not slow."""

    def run():
        with app.app_context():
            try:
                service = get_service()
                service.classifier.score("warm up")
                logger.info("FlaskBB-Guard: %s classifier ready", service.classifier.name)
            except Exception:
                logger.exception("FlaskBB-Guard: warm-up failed")

    thread = threading.Thread(target=run, name="guard-warm-up", daemon=True)
    thread.start()
    return thread


@hookimpl
def flaskbb_additional_setup(app):
    """Preload the AI model when the web server starts (not in tests or other commands)."""
    starting_server = len(sys.argv) > 1 and sys.argv[1] == "run"
    if app.testing or not ai_available():
        return
    if starting_server or app.config.get("GUARD_PRELOAD_MODEL", False):
        warm_up(app)


@hookimpl
def flaskbb_cli(cli, app):
    """Add the ``flaskbb guard scan`` command (FR7)."""

    @cli.group()
    def guard():
        """FlaskBB-Guard toxicity detection commands."""

    @guard.command("scan")
    @click.option(
        "--dry-run", is_flag=True, help="Score posts but save nothing and report nothing."
    )
    @click.option("--rescan", is_flag=True, help="Also re-check posts that already have a score.")
    @click.option("--limit", type=int, default=None, help="Check at most this many posts.")
    def scan(dry_run, rescan, limit):
        """Check existing posts for toxicity and report toxic ones to moderators."""
        service = get_service()
        click.echo(
            f"Scanning posts with the {service.classifier.name} classifier "
            f"(threshold {service.threshold:.0%}){' - DRY RUN' if dry_run else ''}..."
        )
        summary = service.scan_posts(dry_run=dry_run, rescan=rescan, limit=limit)
        click.echo(f"Checked: {summary.checked}")
        click.echo(f"Skipped (staff): {summary.skipped}")
        click.echo(f"Toxic: {summary.toxic}")
        if dry_run:
            click.echo("Dry run: no scores saved and no reports created.")
        else:
            click.echo(f"New reports: {summary.reported}")

    return guard


@hookimpl
def flaskbb_load_migrations():
    """Tell FlaskBB where this plugin's database migrations are."""
    return os.path.join(os.path.dirname(__file__), "migrations")


@hookimpl
def flaskbb_load_setting_groups():
    """Register FlaskBB-Guard's settings with the admin panel."""
    return SETTINGS


@hookimpl
def flaskbb_event_post_save_after(post, is_new):
    """Called by FlaskBB every time a post is saved (new or edited)."""
    try:
        get_service().check_post(post)
    except Exception:
        # fail-open: the post is already saved; detection must never break posting
        post_id = getattr(post, "id", None)
        logger.exception("FlaskBB-Guard: toxicity check failed for post %s", post_id)
