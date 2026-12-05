# CodeDrift

### Autonomous API Breaking-Change & Dependency Degradation Guard

CodeDrift is a dependency management and compatibility analysis platform designed to help developers understand the consequences of dependency updates before accepting them.

It combines multi-ecosystem dependency discovery, vulnerability detection, static API comparison, downstream impact analysis, machine learning-based risk prediction, CI/CD policy evaluation, AI-assisted migration, and automated GitHub pull requests.

[Live Application](https://codedrift-k86r.onrender.com) | [Demo Repository](https://github.com/dushyant2006/smart_order)

---

## Problem Statement

Modern software applications rely heavily on third-party libraries and packages. Although dependency updates introduce new features, security fixes, and performance improvements, they may also introduce incompatible API changes.

These changes can cause:

- Application compatibility issues
- Removed or modified API functions
- Runtime failures
- Potential CI/CD pipeline failures
- Increased maintenance effort
- Security and dependency management challenges

Traditional dependency update workflows help developers identify available updates, but developers may still need to manually investigate their compatibility implications.

CodeDrift aims to shift dependency compatibility analysis from a reactive approach to a proactive approach.

---

## Key Features

### 1. Multi-Ecosystem Dependency Discovery

Automatically scans GitHub repositories and identifies dependency manifests across multiple ecosystems.

Supported manifest formats:

- Python: requirements.txt, pyproject.toml
- JavaScript: package.json
- Java: pom.xml

The system extracts dependency names, version requirements, and available baseline version information.

### 2. Dependency Version Analysis

Integrates with public package registries to identify newer dependency versions.

- PyPI
- npm Registry
- Maven Central

Updates are classified according to major, minor, and patch version changes.

### 3. Dependency Graph

Provides a visual representation of discovered dependencies and their relationship with the analyzed repository.

### 4. Security Analysis

Integrates with the Open Source Vulnerabilities (OSV) API to identify known vulnerabilities.

Features include:

- Baseline version vulnerability analysis
- Candidate version vulnerability analysis
- Vulnerability identifiers and CVE references
- Vulnerability descriptions
- Available fixed versions
- Security status reporting

### 5. API Breaking-Change Detection

Performs static API comparison between existing and candidate Python package versions.

The analysis engine:

1. Retrieves version-specific package metadata from PyPI.
2. Downloads supported Python wheel artifacts.
3. Verifies and extracts package source files.
4. Parses source code using Python AST.
5. Extracts structured API contracts.
6. Compares API contracts using qualified names.
7. Classifies changes using predefined severity rules.

Supported change detection includes:

- Removed functions and classes
- Added mandatory parameters
- Removed parameters
- Modified parameter types
- Changed return type annotations
- Modified default values
- Changed inheritance
- Modified asynchronous function declarations

Severity levels:

- CRITICAL
- HIGH
- MEDIUM
- LOW
- INFO

### 6. Downstream Impact Analysis

Identifies whether detected API changes affect the user's application.

The impact analysis engine consists of:

- Source Scanner
- Symbol Resolver
- Usage Detector
- Impact Scorer

Findings include:

- Affected API
- Source file path
- Line number
- Severity
- Direct usage or potential impact
- Normalized impact score

#### Impact Score Calculation

| Severity | Weight |
|----------|--------|
| Critical | 40 |
| High | 25 |
| Medium | 12 |
| Low | 5 |
| Info | 1 |

Usage multipliers:

- Direct usage: 1.0
- Potential impact: 0.5

The raw score aggregates the highest weighted finding at each distinct affected source location.

The normalized impact score is calculated using:

$$
I = 100(1-e^{-R/40})
$$

Where:

- I = Normalized impact score
- R = Raw weighted impact score
- e = Euler's number

The impact score is a heuristic measure of detected application impact, not a probability of runtime failure.

### 7. Machine Learning-Based Risk Prediction

Uses a Random Forest Classifier to estimate dependency upgrade risk.

#### Model Configuration

| Parameter | Value |
|-----------|-------|
| Algorithm | Random Forest Classifier |
| Number of trees | 150 |
| Maximum depth | 12 |
| Minimum samples per leaf | 3 |
| Class weight | Balanced |
| Default dataset size | 3000 |
| Training split | 80% |
| Testing split | 20% |
| Split strategy | GroupShuffleSplit |
| Model serialization | Joblib |

#### Input Features

1. Major upgrade indicator
2. Minor upgrade indicator
3. Patch upgrade indicator
4. Total breaking changes
5. Critical breaking changes
6. High severity breaking changes
7. Direct usage count
8. Potential impact count
9. Affected files
10. Analysis coverage limitation

#### Risk Classification

| Risk Level | Score |
|------------|-------|
| LOW | Below 35 |
| MEDIUM | 35 to below 70 |
| HIGH | 70 and above |

The model is trained offline and loaded during application execution. New repositories undergo feature extraction and inference without retraining the model.

The current model uses synthetic labeled upgrade scenarios and is intended as a proof of concept. Its scores are not calibrated probabilities of real-world application failure.

### 8. CI/CD Policy Guard

Evaluates dependency analysis results against predefined safety policies.

Default blocking conditions:

- Known vulnerabilities in the baseline dependency
- Impact score greater than 75
- Direct usage of HIGH or CRITICAL breaking changes

Policy decisions:

| Decision | Meaning |
|----------|---------|
| PASSED | No configured policy violations or warnings detected |
| WARNING | Further review or verification required |
| BLOCKED | One or more blocking policies violated |

The policy engine is independent of the ML model and provides an exit code suitable for integration into CI/CD workflows.

The current dashboard provides advisory policy decisions. Actual CI/CD execution and runtime compatibility are not automatically verified.

### 9. AI Migration Assistant

Integrates Google Gemini to provide context-specific migration assistance.

The assistant uses structured analysis information to generate:

- Breaking-change explanations
- Migration recommendations
- Possible replacement APIs
- Suggested remediation approaches
- Compatibility considerations

Core API detection and downstream impact analysis are performed by CodeDrift's own static analysis engine, independently of the generative AI service.

### 10. Automated Dependency Updates

Allows developers to review and approve eligible dependency updates.

The update workflow includes:

1. Review available updates.
2. Check candidate vulnerability status.
3. Verify repository authorization.
4. Create a separate GitHub branch.
5. Modify the supported dependency manifest.
6. Commit the proposed changes.
7. Create a GitHub pull request.
8. Review, merge, and rescan the repository.

CodeDrift does not automatically merge dependency updates into the main branch.

### 11. GitHub Authentication and Authorization

Supports multi-user authentication through GitHub OAuth and repository authorization through GitHub App integration.

Security features include:

- Authenticated user sessions
- User-specific scan history
- Repository permission verification
- Scan ownership validation
- Protected repository write operations
- Public repository URL validation
- Temporary repository workspaces
- Authorized dependency update pull requests

### 12. Quick Scan and Deep Scan

| Feature | Quick Scan | Deep Scan |
|---------|------------|-----------|
| Dependency discovery | Yes | Yes |
| Version analysis | Yes | Yes |
| Security analysis | Yes | Yes |
| API comparison | No | Yes |
| Downstream impact analysis | No | Yes |
| ML risk prediction | No | Yes |

Deep analysis is subject to supported package artifacts, ecosystems, and analysis coverage.

---

## System Architecture

```mermaid
flowchart TD
    A[GitHub Repository URL] --> B[Repository Validation and Cloning]
    B --> C[Dependency Manifest Scanner]
    C --> D[Dependency Extraction and Version Resolution]
    D --> E[PyPI npm Maven Registry APIs]
    E --> F[OSV Security Analysis]
    F --> G[Package Download and Extraction]
    G --> H[AST API Contract Extraction]
    H --> I[Semantic Diff Engine]
    I --> J[Downstream Impact Analysis]
    J --> K[Impact Score]
    K --> L[Random Forest Risk Prediction]
    K --> M[CI/CD Policy Guard]
    F --> M
    L --> N[Structured Analysis Report]
    M --> N
    N --> O[React Dashboard]
    O --> P[Gemini Migration Assistant]
    O --> Q[User Approved Dependency Updates]
    Q --> R[GitHub Pull Request]
    R --> S[Review and Merge]
    S --> T[Repository Rescan]
```

---

## Technology Stack

| Category | Technology |
|----------|------------|
| Frontend | React, Vite, JavaScript, CSS |
| Backend | Python, FastAPI |
| Static Analysis | Python AST |
| Machine Learning | Scikit-learn, Random Forest |
| Model Storage | Joblib |
| Data Processing | Pandas, NumPy |
| Package Registries | PyPI, npm, Maven Central |
| Security Analysis | OSV API |
| Generative AI | Google Gemini |
| Authentication | GitHub OAuth |
| Repository Integration | GitHub REST API, GitHub App |
| Scan Persistence | JSON-based scan storage |
| Testing | Pytest |
| Containerization | Docker |
| Deployment | Render |
| Version Control | Git and GitHub |

---

## Ecosystem Support

| Capability | Python | JavaScript | Java |
|------------|--------|------------|------|
| Dependency discovery | Yes | Yes | Yes |
| Version lookup | Yes | Yes | Yes |
| Security analysis | Yes | Yes | Yes |
| Detailed API comparison | Yes | Planned | Planned |
| Downstream impact analysis | Yes | Planned | Planned |
| ML risk prediction | Yes | Planned | Planned |
| Cloud dependency update PR | Supported formats | Limited | Planned |

Python API comparison currently focuses on supported pure-Python wheel artifacts.

JavaScript update support includes a local update workflow with restrictions on cloud execution.

---

## Project Structure

```text
CodeDrift/
├── src/
│   └── codedrift/
│       ├── api/
│       ├── core/
│       ├── dependency/
│       ├── detection/
│       ├── guard/
│       ├── impact/
│       ├── ml/
│       ├── parser/
│       ├── rag/
│       ├── remediation/
│       ├── repository/
│       ├── security/
│       ├── updates/
│       └── web/
├── frontend/
│   ├── src/
│   ├── package.json
│   └── vite.config.js
├── data/
│   └── ml/
├── tests/
├── .github/
│   └── workflows/
├── Dockerfile
├── pyproject.toml
├── .gitignore
└── README.md
```

### Core Modules

| Module | Responsibility |
|--------|----------------|
| repository | Repository validation, cloning and analysis orchestration |
| dependency | Manifest scanning, dependency extraction, version resolution and package retrieval |
| parser | AST parsing and API contract extraction |
| detection | Semantic API comparison and change classification |
| security | OSV vulnerability analysis |
| impact | Source scanning, symbol resolution and impact scoring |
| ml | Dataset generation, model training, feature extraction and prediction |
| guard | Dependency safety policy evaluation |
| api | Backend endpoints, authentication, scan management and report generation |
| updates | Authorized dependency updates and pull request creation |
| frontend | Interactive analysis dashboard |

The repository also contains earlier analysis and remediation modules developed during previous project phases.

---

## Installation and Local Setup

### Prerequisites

- Python 3.13 recommended
- Node.js 22 recommended
- npm
- Git

### Clone the Repository

```bash
git clone https://github.com/dushyant2006/Mini_project_5sem.git
cd Mini_project_5sem
```

### Install Backend Dependencies

```bash
python -m venv .venv
```

Activate the virtual environment on Windows PowerShell:

```powershell
.\.venv\Scripts\Activate.ps1
```

Install the project:

```bash
python -m pip install --upgrade pip
python -m pip install -e .
```

### Start the Backend

```bash
python -m uvicorn codedrift.api.v2_server:app --host 127.0.0.1 --port 8000
```

### Start the Frontend

Open another terminal:

```bash
cd frontend
npm ci
npm run dev -- --host 127.0.0.1 --port 5173
```

Open:

```text
http://127.0.0.1:5173
```

### Run Tests

```bash
python -m pytest tests -q
```

### Build the Frontend

```bash
cd frontend
npm run build
```

---

## Environment Configuration

Additional integrations require appropriate environment variables.

| Variable | Purpose |
|----------|---------|
| GEMINI_API_KEY | Gemini API authentication |
| GEMINI_MODEL | Configured Gemini model |
| CODEDRIFT_GITHUB_CLIENT_ID | GitHub OAuth client ID |
| CODEDRIFT_GITHUB_CLIENT_SECRET | GitHub OAuth client secret |
| CODEDRIFT_GITHUB_APP_ID | GitHub App identifier |
| CODEDRIFT_GITHUB_APP_PRIVATE_KEY_PATH | GitHub App private key location |
| CODEDRIFT_MULTI_USER | Enable multi-user mode |
| CODEDRIFT_CLOUD_UPDATES | Enable authorized cloud updates |
| CODEDRIFT_CLOUD_ORIGIN | Trusted deployment origin |
| CODEDRIFT_ADMIN_TOKEN | Protected administrative operations |
| CODEDRIFT_SCAN_DIR | Scan storage directory |

GitHub OAuth callback URLs, GitHub App permissions, deployment configuration, and feature flags must be configured for the corresponding environment.

Never commit API keys, access tokens, client secrets, or private keys to the repository.

---

## Demo Repository

SmartOrder is a multi-language order management application created to demonstrate CodeDrift.

Repository:

https://github.com/dushyant2006/smart_order

The original demo includes:

| Dependency | Baseline Version | Ecosystem |
|------------|------------------|-----------|
| Flask | 2.3.2 | PyPI |
| Werkzeug | 2.3.7 | PyPI |
| Jinja2 | 3.1.2 | PyPI |
| Requests | 2.31.0 | PyPI |
| Lodash | 4.17.20 | npm |
| Gson | 2.8.9 | Maven |

The application intentionally uses older dependencies and removed Werkzeug APIs to demonstrate:

- Outdated dependency detection
- Multi-ecosystem analysis
- Known vulnerability detection
- API breaking changes
- Downstream impact findings
- Impact score calculation
- ML risk prediction
- CI/CD policy evaluation
- AI migration assistance
- Automated dependency update pull requests

The demo is intended for educational purposes and should not be used as a production application.

---

## Testing

CodeDrift includes automated tests covering:

- Repository URL validation
- Dependency manifest discovery
- Dependency extraction
- Registry communication
- Package artifact handling
- API contract extraction
- Breaking-change detection
- Symbol resolution
- Downstream impact scoring
- ML feature extraction and prediction
- Policy evaluation
- GitHub authorization
- Scan ownership and user isolation
- Dependency update workflows

The last recorded backend test run reported 381 passing tests.

Passing unit and integration tests do not establish complete runtime compatibility or real-world ML prediction accuracy.

---

## Deployment

CodeDrift is containerized using Docker and deployed on Render.

The production container builds the React frontend and serves the compiled application through the FastAPI backend.

Live application:

https://codedrift-k86r.onrender.com

Deployment availability is subject to hosting and external API service limits.

---

## Current Limitations

- Detailed API comparison currently focuses on supported Python packages.
- Static analysis cannot detect every runtime behaviour change.
- Dynamic imports and complex runtime-generated API usage may not be fully resolved.
- The current ML model is trained using synthetic data.
- ML scores are not calibrated real-world failure probabilities.
- CI/CD policy decisions are currently advisory.
- Actual CI/CD pipeline execution is not automatically monitored.
- Automated updates are limited to supported manifest formats and authorized repositories.
- Security analysis depends on known vulnerabilities available through OSV.
- The hosted application currently focuses on public repository analysis.

---

## Future Scope

- JavaScript and Java API comparison engines.
- Extended multi-ecosystem dependency update support.
- GitHub Actions API and webhook integration.
- Actual CI/CD pipeline outcome monitoring.
- Controlled runtime compatibility testing.
- Real-world dependency upgrade outcome collection.
- Feedback-based machine learning.
- Periodic model retraining.
- Automated CI/CD policy enforcement.
- Improved transitive dependency analysis.
- Extended support for dynamic API usage detection.

### Proposed Feedback-Based Learning

```mermaid
flowchart TD
    A[Dependency Upgrade Analysis] --> B[ML Risk Prediction]
    B --> C[Approved Pull Request]
    C --> D[Actual CI/CD Execution]
    D --> E[Verified Upgrade Outcome]
    E --> F[Real-World Labeled Dataset]
    F --> G[Periodic Offline Retraining]
    G --> H[Improved Risk Model]
    H --> B
```

This proposed mechanism will help replace synthetic training data with verified real-world upgrade outcomes.

---

## Contributors

- Dushyant Sharma
- Gagan Rajoria
- Prithvi Saini

### Project Mentor

Ms. Anushka Shukla

Department of Computer Engineering and Applications  
GLA University, Mathura

---

## Conclusion

CodeDrift provides an integrated workflow for dependency discovery, security analysis, API compatibility assessment, application-specific impact detection, risk prediction, and controlled dependency updates.

Its objective is to help developers make informed dependency upgrade decisions before potential compatibility issues reach their applications.

**Understand the impact before accepting the update.**
