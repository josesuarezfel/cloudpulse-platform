# Contributing to CloudPulse Platform

Thank you for contributing to **CloudPulse Platform**!

## Development Workflow

1. Fork or branch from `main` using a descriptive branch name (`feat/...`, `fix/...`, `docs/...`).
2. Keep the core runtime (`cloudpulse/`) dependency-free on Python 3.12 standard library.
3. Add unit and/or live HTTP integration tests under `tests/` for every new endpoint, rule, or engine.
4. Run the full verification suite before opening a Pull Request:
   ```bash
   python3 -m compileall -q cloudpulse tests
   python3 -m unittest discover -s tests -v
   ```
5. If modifying Terraform under `infra/terraform/`, run:
   ```bash
   terraform fmt -check -recursive infra/terraform/
   ```

## Commit Style

Follow [Conventional Commits](https://www.conventionalcommits.org/):
- `feat(scope): ...` for new capabilities
- `fix(scope): ...` for bug fixes
- `test(scope): ...` for unit/integration tests
- `ci(scope): ...` for GitHub Actions and security scans
- `docs(scope): ...` for documentation, ADRs, and OpenAPI updates
