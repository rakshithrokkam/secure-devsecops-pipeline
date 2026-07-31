# Secure CI/CD Pipeline for a Flask App

A portfolio project that demonstrates a DevSecOps delivery path: tests, source-code analysis, secret discovery, dependency and container assessment, runtime testing, a policy gate, and deployment to EC2 only after all controls pass.

> **Training status:** the first commit is intentionally vulnerable. The comments in `app/app.py` identify the two teaching flaws. Do not deploy this baseline publicly. The goal is to capture the failing pipeline, then apply the remediation steps below.

## Architecture

```mermaid
flowchart LR
  Dev[Developer push / PR] --> T[Lint + pytest]
  T --> S[Semgrep SAST]
  S --> G[Gitleaks history scan]
  G --> P[pip-audit SCA]
  P --> B[Docker build]
  B --> C[Trivy image scan]
  C --> Z[OWASP ZAP active DAST]
  Z --> Q{Quality gate}
  Q -->|all pass| E[SSH: EC2 Docker host]
  Q -->|finding| R[Pipeline fails; no deploy]
```

The workflow deliberately completes the scans before failing at the quality gate. This provides a fuller report in one run; deployment is still impossible until every required result succeeds.

## Repository map

| Path | Purpose and design decision |
|---|---|
| `app/app.py` | Flask application factory with homepage, login, database search, and `/health`. The factory supports isolated tests. Intentional vulnerabilities are marked inline. |
| `app/templates/` | Minimal HTML views. Jinja auto-escaping is retained so the SQL injection demo remains focused. |
| `tests/` | Fast behavior checks that run before costlier security scans. |
| `requirements.txt` | Explicit direct Python dependencies, allowing reproducible audits. |
| `Dockerfile` | Multi-stage build, slim Python images, no build tooling in runtime, and a non-root process. |
| `.dockerignore` | Prevents Git history, tests, databases, and local files from entering the image context. |
| `.semgrep.yml` | Project rules that classify the two deliberate code flaws as `ERROR` with High severity metadata. |
| `.gitleaks.toml` | Strict Gitleaks configuration; it intentionally contains no broad exclusions. |
| `.zap/rules.tsv` | ZAP policy: SQL injection and reflected XSS are release-blocking; header items remain reports. |
| `.github/workflows/pipeline.yml` | Commented CI/CD implementation, including EC2 deployment and each gate's policy. |

## Security controls and OWASP mapping

| Tool | Control | What it catches | OWASP Top 10 relationship | Gate policy |
|---|---|---|---|---|
| Ruff + pytest | Quality | Syntax, style, regressions, broken health endpoint | Supports secure engineering | Any failure blocks |
| Semgrep | SAST | Source patterns such as hardcoded secrets and unsafe SQL construction | A02 Cryptographic Failures; A03 Injection | Custom High rules use `ERROR` and fail |
| Gitleaks | Secret scanning | Credentials in files **and Git history** | A02 Cryptographic Failures | Any verified secret blocks (no CVSS model) |
| pip-audit | SCA | Known CVEs in Python packages | A06 Vulnerable and Outdated Components | Any known CVE blocks; stricter than High/Critical |
| Trivy | Image/SCA | OS and language package CVEs in the built image | A06 Vulnerable and Outdated Components | `HIGH,CRITICAL`, exit code 1 |
| OWASP ZAP full scan | DAST | Runtime attack surface, reflected XSS and SQL injection probes | A03 Injection; A05 Security Misconfiguration | `.zap/rules.tsv` fails SQLi/XSS alerts |

## Run locally

Prerequisites: Python 3.12+, Docker Desktop, and Git.

```powershell
python -m venv .venv
.\.venv\Scripts\Activate.ps1
python -m pip install -r requirements.txt pytest ruff
ruff check app tests
pytest -q
docker compose up --build
```

Open `http://localhost:8000`, use `demo` / `demo-password`, and check `http://localhost:8000/health`.

To publish it as a GitHub project (Gitleaks needs Git history to deliver its full value):

```powershell
git init
git add .
git commit -m "Initial intentionally vulnerable DevSecOps baseline"
# Create an empty GitHub repository, then add its URL and push main.
git branch -M main
git remote add origin https://github.com/YOUR-USER/secure-devsecops-pipeline.git
git push -u origin main
```

## Pipeline order: why it matters

1. Tests are fastest and prevent scanning a plainly broken application.
2. SAST gives immediate code-level feedback before packaging.
3. Gitleaks examines the full repository history so a removed-but-committed secret is not missed.
4. SCA examines third-party risk before an image is built.
5. The Docker build produces the immutable artifact every later container step assesses.
6. Trivy checks that exact artifact, including its OS layer.
7. ZAP launches that same artifact and assesses observable behavior. Unlike ZAP baseline, the full scan actively probes injection paths.
8. The quality gate aggregates the earlier outcomes and blocks releases.
9. Only a successful `main` push transfers the already-assessed image archive to EC2.

## Configure GitHub Actions and EC2

1. Create an Ubuntu EC2 instance within your AWS free-tier eligibility and allow inbound TCP **80** from the audiences you want and TCP **22** only from your own trusted IP/network.
2. Install Docker on the instance, add the deployment user to the `docker` group, then log out and back in. Verify `docker ps` works without `sudo`.
3. In the repository, add GitHub Actions secrets: `EC2_HOST` (public IP/DNS), `EC2_USER` (for example `ubuntu`), and `EC2_SSH_KEY` (the complete private-key text). Never place the private key in this repository.
4. Create a GitHub Environment named `production` and optionally require manual approval. The workflow already references it.
5. Push to `main` only after remediation. The job copies a commit-tagged `image.tar`, loads it remotely, replaces the running container, and exposes the app at port 80.

For a public portfolio deployment, also put a reverse proxy/TLS layer in front of EC2, restrict SSH, patch the host, and use a cloud security group—Docker alone is not an internet-facing security boundary.

## Expected initial findings and remediation walkthrough

1. Push this initial baseline and save the failing Actions run/artifacts as portfolio evidence. Semgrep should flag both marked High rules. ZAP may also report missing headers; its current policy keeps those as visible warnings.
2. Fix one issue at a time. First replace the hardcoded key with `app.config["SECRET_KEY"] = os.environ["FLASK_SECRET_KEY"]`, set it locally/through deployment secrets, then commit and rerun. Semgrep should retain only the SQL finding.
3. Replace the unsafe `/search` construction with:

   ```python
   sql = "SELECT username FROM users WHERE username LIKE ?"
   users = get_db().execute(sql, (f"%{query}%",)).fetchall()
   ```

   Commit and rerun. Semgrep should pass. Keep `FLASK_SECRET_KEY` configured in every runtime environment.
4. Resolve anything reported by pip-audit or Trivy by upgrading deliberately and testing. Do not blindly use the latest version; review changelogs and compatibility first.
5. For a hardened version, add security headers (CSP, `X-Content-Type-Options`, `X-Frame-Options`) and make them `FAIL` in `.zap/rules.tsv` once the app complies.
6. Confirm every stage and the quality gate are green. Only then can deployment execute.

## Findings log template

Copy this row for each discovery and keep it updated in pull requests.

| Date | Tool / rule | Severity | Evidence | Root cause | Before | Fix | Verification | Status |
|---|---|---|---|---|---|---|---|---|
| YYYY-MM-DD | Semgrep / `sqlite-string-concatenation` | High | Pipeline URL or artifact | User input concatenated into SQL | Dynamic SQL string | Parameterized query | Semgrep pass + search test pass | Fixed |
| YYYY-MM-DD | Semgrep / `flask-hardcoded-secret` | High | Pipeline URL or artifact | Secret committed in source | Literal config value | Environment-injected secret | Semgrep pass + app starts | Fixed |

## Interview-ready talking points

1. **Why is the quality gate at the end rather than failing immediately?** I preserve the fail state of each scanner but let independent checks finish, giving developers a single actionable report. The quality gate and deploy condition guarantee no unsafe artifact reaches EC2.
2. **Why scan the Docker image after dependency scanning?** pip-audit sees declared Python packages; Trivy examines the final artifact and also catches operating-system packages and the actual resolved image layers.
3. **How do you prevent secret exposure?** Gitleaks clones full history, GitHub secrets provide deployment keys at runtime, and the secret is never in code. If a real secret is found, I rotate it first; deleting a line does not remove Git history.
4. **What is the difference between SAST and DAST here?** Semgrep detects the dangerous construction directly in source. ZAP attacks the running container and validates externally observable weaknesses; they provide complementary coverage.
5. **How would you make EC2 production-ready?** Use a least-privilege IAM role, SSM or restricted SSH, security groups, TLS termination, patching/monitoring, encrypted secrets, rollback/health checks, and a registry or signed image provenance instead of a simple image archive.
