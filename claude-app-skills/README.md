# Skills for the Claude app

`all-skills.zip` holds every skill that works in regular Claude chats, as one plugin (75 skills):

- my-skills: cheat sheet ("which skills do I have?")
- caveman, ultracave, caveman-help, caveman-commit, caveman-review
- i-have-adhd (starts when you say "use i-have-adhd")
- visual-explainer, apple-design
- 66 book frameworks and guided journeys from [wondelai/skills](https://github.com/wondelai/skills) (MIT)

## Install

1. claude.ai: Plugins. Remove the older "My skills" and "skill-pack" plugins first, so no skill is listed twice.
2. Add, then Upload plugin, then pick `all-skills.zip`.
3. Settings, then Your Claude, then Instructions: replace the old text with `preferences.txt`.

Claude Code only (not in the ZIP): watch, archify, archify-pr, Understand-Anything. They load from `.claude/` in this repo.
