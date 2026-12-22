# Security

Fixes go to the latest version on `main`.

## Report a vulnerability

Please do not publish the details in an issue. Open an issue that only says you have a security report, without how it works, and
the maintainer will arrange a private way to receive it.

## What stays on your computer

- `data/` holds recordings, clips, the database, sign-ins and browser profiles. `.env` and `ai.json` can hold keys. Git ignores all of them.
- The app listens on `127.0.0.1` by default. Read [the deployment guide](docs/DEPLOY.md) before opening it to a network, and turn accounts on.
- Signing in to a platform happens on that platform's own page, in a separate browser window. TurboCut does not ask for or store the password. The session stays in that window's profile inside `data/`.
