# Hangman - Game

Hangman game with highscore tracking made with python and compiles to windows, linux, macOS

## Rules for agents

- Every new rule for agents must be added to this file (AGENTS.md), not to CLAUDE.md or
  any other agent-specific file. Those files only point here.

## README.md

- Always update README.md when necessary

## Releases

- When you push code to `main` that needs a new release (changes to the game, the build
  scripts, the installers or anything else that ends up in what users download), also
  create and push a new version tag so GitHub Actions builds the installers and publishes
  the GitHub Release:

  ```bash
  git tag vX.Y.Z
  git push origin vX.Y.Z
  ```

- Pick the next version from the latest tag (`git tag --sort=-v:refname | head -1`) using
  semantic versioning: patch (`v1.1.1` → `v1.1.2`) for fixes, minor (`v1.1.1` → `v1.2.0`)
  for new features, major (`v1.1.1` → `v2.0.0`) for breaking changes.
- Never move or reuse a tag that was already pushed; always create a new one.
- Changes that don't affect what users download (docs only, agent rules, comments) don't
  need a new tag.
