# Contributing to Posture Guardian

Thank you for taking the time to contribute.

## Development setup

1. Fork the repository
2. Create a branch: `git checkout -b feat/your-feature`
3. Follow the **Manual setup** instructions in the README
4. Make your changes and add tests where applicable
5. Commit with a clear message: `feat: add eye-tracking fatigue module`
6. Open a Pull Request against `main`

## Code style

- **Python**: Black formatting, 88 char line length, type hints encouraged
- **JavaScript**: Prettier defaults, functional React components only
- **Commits**: Conventional Commits (`feat:`, `fix:`, `docs:`, `refactor:`)

## What we want

- New platform support (especially Windows webcam fixes)
- LLM prompt improvements (better nudge variety)
- UI improvements and new pages
- Tests for the RL reward function
- Performance benchmarks

## What we don't want (yet)

- Cloud integrations (privacy-absolute is a core principle)
- Subscription/monetization features
- Electron wrapper (Docker-first for now)

## Opening issues

Please use the issue templates. Include:
- OS + version
- Python / Node version
- Camera hardware
- Full error traceback