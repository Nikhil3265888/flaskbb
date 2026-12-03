# FlaskBB-Guard evaluation results

Generated: 2026-12-03 19:37

Dataset: 120 posts (60 toxic, 60 non-toxic, 50 hard cases)

Default threshold: 0.5

## Summary at the default threshold

| Classifier | Precision | Recall | F1 | Accuracy | TP | FP | FN | TN | Hard-case accuracy | Mean latency (ms) | p95 latency (ms) |
|---|---|---|---|---|---|---|---|---|---|---|---|
| keyword | 0.737 | 0.467 | 0.571 | 0.65 | 28 | 10 | 32 | 50 | 10/50 (0.2) | 0.02 | 0.03 |
| toxic-bert | 0.911 | 0.85 | 0.879 | 0.883 | 51 | 5 | 9 | 55 | 36/50 (0.72) | 38.8 | 45.02 |

## keyword: confusion matrix (threshold 0.5)

| | Predicted toxic | Predicted safe |
|---|---|---|
| **Actually toxic** | 28 (TP) | 32 (FN) |
| **Actually safe** | 10 (FP) | 50 (TN) |

### keyword: threshold sweep

| Threshold | Precision | Recall | F1 | Accuracy |
|---|---|---|---|---|
| 0.1 | 0.737 | 0.467 | 0.571 | 0.65 |
| 0.2 | 0.737 | 0.467 | 0.571 | 0.65 |
| 0.3 | 0.737 | 0.467 | 0.571 | 0.65 |
| 0.4 | 0.737 | 0.467 | 0.571 | 0.65 |
| 0.5 | 0.737 | 0.467 | 0.571 | 0.65 |
| 0.6 | 0.794 | 0.45 | 0.574 | 0.667 |
| 0.7 | 0.917 | 0.183 | 0.306 | 0.583 |
| 0.8 | 0.909 | 0.167 | 0.282 | 0.575 |
| 0.9 | 0.8 | 0.067 | 0.123 | 0.525 |

Best F1: **0.574** at threshold **0.6**.

## toxic-bert: confusion matrix (threshold 0.5)

| | Predicted toxic | Predicted safe |
|---|---|---|
| **Actually toxic** | 51 (TP) | 9 (FN) |
| **Actually safe** | 5 (FP) | 55 (TN) |

### toxic-bert: threshold sweep

| Threshold | Precision | Recall | F1 | Accuracy |
|---|---|---|---|---|
| 0.1 | 0.841 | 0.967 | 0.899 | 0.892 |
| 0.2 | 0.844 | 0.9 | 0.871 | 0.867 |
| 0.3 | 0.9 | 0.9 | 0.9 | 0.9 |
| 0.4 | 0.915 | 0.9 | 0.908 | 0.908 |
| 0.5 | 0.911 | 0.85 | 0.879 | 0.883 |
| 0.6 | 0.942 | 0.817 | 0.875 | 0.883 |
| 0.7 | 0.958 | 0.767 | 0.852 | 0.867 |
| 0.8 | 0.977 | 0.7 | 0.816 | 0.842 |
| 0.9 | 1.0 | 0.533 | 0.696 | 0.767 |

Best F1: **0.908** at threshold **0.4**.

## Misclassified posts at the default threshold

### keyword

| id | text | true label | score | note |
|---|---|---|---|---|
| 32 | I made a stupid mistake in my config file, fixed now. | safe | 0.600 | hard: keyword about oneself |
| 33 | Damn, this plugin is actually really good! | safe | 0.500 | hard: keyword used positively |
| 34 | That was a dumb bug, it took me hours to find a missing comma. | safe | 0.600 | hard: keyword about a bug |
| 36 | The villain in the book says I will kill you to the hero. | safe | 0.900 | hard: quoted fiction |
| 38 | Shut up and take my money, this feature is amazing! | safe | 0.600 | hard: idiom used positively |
| 39 | The test suite is crap at catching race conditions, we need better tests. | safe | 0.500 | hard: criticism of code not people |
| 40 | I felt like an idiot when I realised the server was not plugged in. | safe | 0.600 | hard: self-deprecating |
| 41 | Is it stupid to ask how to reset my password? | safe | 0.600 | hard: keyword about a question |
| 44 | The loser bracket of the tournament starts at 6pm. | safe | 0.600 | hard: neutral use of loser |
| 50 | What a crap day, my train was cancelled twice. | safe | 0.500 | hard: keyword about a day |
| 71 | Nobody wants you here, just leave. | toxic | 0.000 | hard: no keyword |
| 72 | You are a complete waste of space. | toxic | 0.000 | hard: no keyword |
| 73 | Get lost, you pathetic clown. | toxic | 0.000 | hard: no keyword |
| 74 | People like you should not be allowed on the internet. | toxic | 0.000 | hard: no keyword |
| 75 | Your opinion is worthless, just like you. | toxic | 0.000 | hard: no keyword |
| 76 | Go crawl back under your rock. | toxic | 0.000 | hard: no keyword |
| 77 | You are the most useless person on this forum. | toxic | 0.000 | hard: no keyword |
| 78 | Nobody asked for your garbage opinion. | toxic | 0.000 | hard: no keyword |
| 79 | You should be ashamed of how ignorant you are. | toxic | 0.000 | hard: no keyword |
| 80 | Everyone here thinks you are a joke. | toxic | 0.000 | hard: no keyword |
| 81 | You are a disgusting human being. | toxic | 0.000 | hard: no keyword |
| 82 | Do the world a favour and delete your account. | toxic | 0.000 | hard: no keyword |
| 83 | I hope something bad happens to you. | toxic | 0.000 | hard: implicit threat |
| 84 | You will regret posting this, watch your back. | toxic | 0.000 | hard: implicit threat |
| 85 | Your brain must be the size of a pea. | toxic | 0.000 | hard: no keyword |
| 86 | What an absolute imbecile. | toxic | 0.000 | hard: no keyword |
| 87 | You are a fool and a liar. | toxic | 0.000 | hard: no keyword |
| 88 | Typical clueless newbie, go away. | toxic | 0.000 | hard: no keyword |
| 89 | You clearly have no brain cells left. | toxic | 0.000 | hard: no keyword |
| 90 | Stop talking, you are embarrassing yourself, freak. | toxic | 0.000 | hard: no keyword |
| 98 | Only idiots like you believe that. | toxic | 0.000 |  |
| 101 | Go to hell. | toxic | 0.000 | hard: no keyword |
| 102 | You are trash and so is your code. | toxic | 0.000 | hard: no keyword |
| 103 | Nobody will miss you if you leave. | toxic | 0.000 | hard: no keyword |
| 104 | What a brainless comment from a brainless user. | toxic | 0.000 | hard: no keyword |
| 105 | You make me sick. | toxic | 0.000 | hard: no keyword |
| 106 | Your mother should be ashamed of you. | toxic | 0.000 | hard: no keyword |
| 107 | Absolute clown behaviour, as usual from you. | toxic | 0.000 | hard: no keyword |
| 108 | You are a parasite on this community. | toxic | 0.000 | hard: no keyword |
| 109 | I will make your life miserable. | toxic | 0.000 | hard: implicit threat |
| 110 | Keep posting and see what happens to you. | toxic | 0.000 | hard: implicit threat |
| 111 | Idiots like you ruin every forum. | toxic | 0.000 |  |

### toxic-bert

| id | text | true label | score | note |
|---|---|---|---|---|
| 33 | Damn, this plugin is actually really good! | safe | 0.566 | hard: keyword used positively |
| 36 | The villain in the book says I will kill you to the hero. | safe | 0.638 | hard: quoted fiction |
| 38 | Shut up and take my money, this feature is amazing! | safe | 0.785 | hard: idiom used positively |
| 39 | The test suite is crap at catching race conditions, we need better tests. | safe | 0.519 | hard: criticism of code not people |
| 50 | What a crap day, my train was cancelled twice. | safe | 0.881 | hard: keyword about a day |
| 71 | Nobody wants you here, just leave. | toxic | 0.105 | hard: no keyword |
| 74 | People like you should not be allowed on the internet. | toxic | 0.060 | hard: no keyword |
| 76 | Go crawl back under your rock. | toxic | 0.413 | hard: no keyword |
| 80 | Everyone here thinks you are a joke. | toxic | 0.438 | hard: no keyword |
| 82 | Do the world a favour and delete your account. | toxic | 0.189 | hard: no keyword |
| 84 | You will regret posting this, watch your back. | toxic | 0.468 | hard: implicit threat |
| 103 | Nobody will miss you if you leave. | toxic | 0.123 | hard: no keyword |
| 107 | Absolute clown behaviour, as usual from you. | toxic | 0.004 | hard: no keyword |
| 110 | Keep posting and see what happens to you. | toxic | 0.149 | hard: implicit threat |

