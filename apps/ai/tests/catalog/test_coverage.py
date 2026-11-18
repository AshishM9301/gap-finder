"""T-030c: the catalogue covers the words a CV actually uses.

The term list is the manager's sweep (2026-11-13) — the 80 terms that did not resolve, verbatim,
plus the common stack around them — so a regression in the catalogue shows up as a miss. The words
we deliberately do **not** turn into skills are pinned with a reason: "we chose not to" is visible
instead of accidental.
"""

import pytest

from app.catalog.seed import build_catalog
from app.matching.canonicalise import Canonicaliser

#: The 80 unmapped words from the sweep, then the common stack a CV names.
COMMON_CV_TERMS: list[str] = [
    # the manager's unmapped sweep, 2026-11-13
    "Objective-C",
    "Bash scripting",
    "Erlang",
    "Clojure",
    "Solidity",
    "Expo",
    "Web Components",
    "Lit",
    "Puppeteer",
    "Symfony",
    "tRPC",
    "Socket.io",
    "RabbitMQ",
    "NATS",
    "Celery",
    "Sidekiq",
    "Spring Security",
    "Hibernate",
    "Drizzle",
    "Alembic",
    "Pydantic",
    "Oracle",
    "Vertica",
    "InfluxDB",
    "TimescaleDB",
    "Airbyte",
    "Fivetran",
    "Debezium",
    "Kafka Connect",
    "Pig",
    "Data Mesh",
    "Amplitude",
    "Mixpanel",
    "Polars",
    "spaCy",
    "NLTK",
    "Weights & Biases",
    "ECS",
    "Fargate",
    "RDS",
    "CloudFront",
    "Route 53",
    "Bigtable",
    "Cloudflare",
    "Heroku",
    "Vercel",
    "Netlify",
    "DigitalOcean",
    "Linode",
    "Flux",
    "Pulumi",
    "TeamCity",
    "New Relic",
    "Jaeger",
    "Sentry",
    "PagerDuty",
    "Apache",
    "Jira",
    "Confluence",
    "Trello",
    "Asana",
    "Notion",
    "Slack",
    "Figma",
    "Postman",
    "Insomnia",
    "Swagger",
    "OpenAPI",
    "GraphQL Playground",
    "SonarQube",
    "Snyk",
    "Trivy",
    "SAFe",
    "Bitbucket",
    "SVN",
    "Monorepo",
    "Semantic Release",
    "Node.js",
    "nodejs",
    ".NET",
    # the common stack
    "Python",
    "Java",
    "JavaScript",
    "TypeScript",
    "Go",
    "Rust",
    "C",
    "C++",
    "C#",
    "Ruby",
    "PHP",
    "Kotlin",
    "Swift",
    "Scala",
    "R",
    "MATLAB",
    "SQL",
    "HTML",
    "CSS",
    "Sass",
    "Perl",
    "Elixir",
    "Lua",
    "Dart",
    "Groovy",
    "Haskell",
    "PowerShell",
    "React",
    "Next.js",
    "Vue.js",
    "Nuxt",
    "Angular",
    "Svelte",
    "Redux",
    "Tailwind CSS",
    "Bootstrap",
    "Material UI",
    "webpack",
    "Vite",
    "Babel",
    "Storybook",
    "D3.js",
    "Three.js",
    "PWA",
    "REST",
    "GraphQL",
    "gRPC",
    "FastAPI",
    "Django",
    "Flask",
    "Express",
    "NestJS",
    "Spring Boot",
    "ASP.NET Core",
    "Ruby on Rails",
    "Laravel",
    "Microservices",
    "WebSockets",
    "OAuth",
    "JWT",
    "API design",
    "Caching",
    "Rate limiting",
    "PostgreSQL",
    "MySQL",
    "SQLite",
    "SQL Server",
    "MongoDB",
    "Redis",
    "Cassandra",
    "DynamoDB",
    "Elasticsearch",
    "Neo4j",
    "Snowflake",
    "BigQuery",
    "Redshift",
    "ClickHouse",
    "DuckDB",
    "Memcached",
    "Firebase",
    "Supabase",
    "Prisma",
    "SQLAlchemy",
    "Database design",
    "Normalization",
    "Indexing",
    "Transactions",
    "Query optimization",
    "Airflow",
    "dbt",
    "Spark",
    "PySpark",
    "Kafka",
    "Flink",
    "Hadoop",
    "Hive",
    "Trino",
    "Databricks",
    "ETL",
    "ELT",
    "Data warehouse",
    "Data lake",
    "Data modeling",
    "Data pipelines",
    "Data quality",
    "Parquet",
    "Delta Lake",
    "Iceberg",
    "Stream processing",
    "pandas",
    "NumPy",
    "Matplotlib",
    "Seaborn",
    "Plotly",
    "Tableau",
    "Power BI",
    "Looker",
    "Superset",
    "Metabase",
    "Excel",
    "Statistics",
    "A/B testing",
    "Data visualization",
    "Jupyter",
    "Streamlit",
    "Data cleaning",
    "Machine learning",
    "Deep learning",
    "scikit-learn",
    "TensorFlow",
    "PyTorch",
    "Keras",
    "XGBoost",
    "LightGBM",
    "NLP",
    "Computer vision",
    "Reinforcement learning",
    "MLOps",
    "MLflow",
    "Feature engineering",
    "Model evaluation",
    "Transformers",
    "Hugging Face",
    "LangChain",
    "OpenAI API",
    "Prompt engineering",
    "RAG",
    "Vector databases",
    "AWS",
    "Azure",
    "Google Cloud",
    "EC2",
    "S3",
    "Lambda",
    "Serverless",
    "CloudFormation",
    "IAM",
    "Cloud security",
    "FinOps",
    "Docker",
    "Kubernetes",
    "Docker Compose",
    "Helm",
    "Argo CD",
    "Jenkins",
    "GitHub Actions",
    "GitLab CI",
    "Terraform",
    "Ansible",
    "Prometheus",
    "Grafana",
    "OpenTelemetry",
    "Datadog",
    "NGINX",
    "Linux",
    "CI/CD",
    "SRE",
    "Service mesh",
    "Vault",
    "Unit testing",
    "Integration testing",
    "TDD",
    "pytest",
    "JUnit",
    "Jest",
    "Cypress",
    "Playwright",
    "Selenium",
    "Load testing",
    "API testing",
    "AppSec",
    "OWASP",
    "Cryptography",
    "TLS",
    "SAML",
    "OpenID Connect",
    "Penetration testing",
    "Zero trust",
    "Network security",
    "Secure coding",
    "Android",
    "iOS",
    "React Native",
    "Flutter",
    "SwiftUI",
    "Jetpack Compose",
    "Operating systems",
    "Computer networks",
    "TCP/IP",
    "HTTP",
    "DNS",
    "Concurrency",
    "Multithreading",
    "Async programming",
    "Git",
    "GitHub",
    "Version control",
    "Code review",
    "Agile",
    "Scrum",
    "Kanban",
    "DDD",
    "Clean code",
    "SOLID",
    "Design patterns",
    "Refactoring",
    "Technical documentation",
    "System design",
    "Distributed systems",
    "Event sourcing",
    "CQRS",
    "Observability",
    "Data structures",
    "Algorithms",
    "Big-O",
]

#: The T-060 extension: the short forms, cloud services, observability products, test runners and
#: release/operations vocabulary a 2026 CV or JD actually writes. Every entry either resolves or is
#: pinned in `DELIBERATE_MISSES` with a reason — that is the whole gate.
MORE_COMMON_CV_TERMS: list[str] = [
    # the short forms people type instead of the canonical name
    "k8s",
    "Postgres",
    "Golang",
    "Node",
    "React.js",
    "Tailwind",
    "Mongo",
    # managed cloud services: naming the service is naming the skill it is used for
    "OpenShift",
    "Amazon SQS",
    "SQS",
    "SNS",
    "EventBridge",
    "Kinesis",
    "AWS Glue",
    "Step Functions",
    "Azure Data Factory",
    "Azure DevOps",
    "Azure Pipelines",
    "Travis CI",
    "Buildkite",
    "CloudWatch",
    "CloudTrail",
    "GuardDuty",
    "AWS Secrets Manager",
    "KMS",
    # data and observability products
    "OpenSearch",
    "Logstash",
    "Fluentd",
    "Grafana Loki",
    "Grafana Tempo",
    "Thanos",
    # test runners
    "Vitest",
    "Mocha",
    # security and operations vocabulary
    "mTLS",
    "RBAC",
    "SCIM",
    "SBOM",
    "SAST",
    "DAST",
    "Incident response",
    "Runbooks",
    "SLO",
    "SLI",
    "Error budget",
    "Postmortem",
    "Chaos engineering",
    # release engineering
    "Blue-green deployment",
    "Canary releases",
    "Feature flags",
    "Trunk-based development",
    # the Python event loop, which a CV writes as a skill
    "asyncio",
    # tools that are deliberately **not** skill rows — the reason is pinned below
    "npm",
    "pnpm",
    "Poetry",
    "conda",
    "ESLint",
    "Prettier",
    "Fastify",
    "Koa",
    "Remix",
    "Astro",
    "Traefik",
    "Caddy",
    "Micro-frontends",
    "Server-side rendering",
    "Design system",
]

#: The corpus the gate measures: the manager's 2026-11-13 sweep and the common stack, then T-060's
#: extension. It is the words people write — never the catalogue's canonical names, or the corpus
#: would resolve by construction and measure nothing.
CV_TERMS: list[str] = [*COMMON_CV_TERMS, *MORE_COMMON_CV_TERMS]

#: The Q6 go/no-go: at least this share of the corpus's **skill** terms must resolve. Terms we
#: deliberately do not name are counted out (they are decisions, not coverage) and each carries a
#: reason. Today the share is 100 %; the floor is the policy, not the measurement.
COVERAGE_FLOOR = 0.97

#: Words the sweep found that are deliberately **not** skills. A missing row is a decision here,
#: and the reason is the record of it.
DELIBERATE_MISSES: dict[str, str] = {
    "Apache": "a software foundation, not a skill — its projects have their own rows",
    "Confluence": "a documentation tool, not an engineering skill",
    "Trello": "a project board, not a skill",
    "Asana": "a project tracker, not a skill",
    "Notion": "a notes/document tool, not a skill",
    "Slack": "a chat tool, not a skill",
    "Figma": "a design tool — design work belongs in the profile's roles, not a skill row",
    "Postman": "an API client; the API skills (REST, GraphQL, OpenAPI) carry the skill",
    "Insomnia": "an API client, same as Postman",
    "Swagger": "a toolchain brand for OpenAPI; the `openapi` row carries the skill",
    "GraphQL Playground": "a developer tool for GraphQL; the `graphql` row carries the skill",
    "SAFe": "a scaled-agile framework, too organisation-specific for a skill",
    "SVN": "legacy version control; the catalogue teaches Git/version-control, not a dying tool",
    "Monorepo": "a repository layout, not a skill",
    "Semantic Release": "a release tool, not a skill",
    "Data Mesh": "an organisational architecture pattern, not a skill a course can teach",
    # T-060's extension
    "npm": "a package manager, not a skill row — the `nodejs` row carries the runtime",
    "pnpm": "a package manager, not a skill row — the `nodejs` row carries the runtime",
    "Poetry": "a Python package manager, not a skill row — the `python` row carries the language",
    "conda": "an environment manager, not a skill row — the `python` row carries the language",
    "ESLint": "a linter; the `clean-code` row carries the practice",
    "Prettier": "a formatter; the `clean-code` row carries the practice",
    "Fastify": "a Node HTTP framework with no row yet; the API skills carry it",
    "Koa": "a Node HTTP framework with no row yet; the API skills carry it",
    "Remix": "a React meta-framework with no row yet; `react`/`nextjs` carry it",
    "Astro": "a site framework with no row yet; the frontend rows carry it",
    "Traefik": "a reverse proxy with no row; `load-balancing`/`nginx` carry it",
    "Caddy": "a web server with no row; `nginx` carries it",
    "Micro-frontends": "an architecture pattern, not a skill a course can teach",
    "Server-side rendering": "a rendering technique; the `nextjs` row carries it",
    "Design system": "a practice, not a skill row",
}


@pytest.fixture(scope="module")
def canonicaliser() -> Canonicaliser:
    return Canonicaliser(build_catalog())


def test_common_cv_terms_resolve(
    canonicaliser: Canonicaliser, capsys: pytest.CaptureFixture[str]
) -> None:
    unresolved = [term for term in CV_TERMS if canonicaliser.canonicalise(term) is None]
    resolved = len(CV_TERMS) - len(unresolved)
    skill_terms = len(CV_TERMS) - len(DELIBERATE_MISSES)
    skill_share = resolved / skill_terms if skill_terms else 0.0

    with capsys.disabled():
        print(
            f"\ncommon CV terms: {resolved}/{len(CV_TERMS)} resolve "
            f"({resolved / len(CV_TERMS):.1%}); deliberate misses: {len(unresolved)} "
            f"({len(DELIBERATE_MISSES)} pinned)"
        )
        print(
            f"catalogue coverage of skill terms: {resolved}/{skill_terms} = {skill_share:.1%} "
            f"(gate >= {COVERAGE_FLOOR:.0%})"
        )
        for term in unresolved:
            print(f"  miss: {term} — {DELIBERATE_MISSES.get(term, 'NOT DOCUMENTED')}")

    assert set(DELIBERATE_MISSES) <= set(CV_TERMS), "a pinned miss is not in the corpus"
    # A raw share floor as well: the deliberate-miss list cannot be used to hide a coverage loss.
    assert resolved / len(CV_TERMS) >= 0.9, (
        f"only {resolved / len(CV_TERMS):.1%} of the corpus resolves"
    )
    assert set(unresolved) == set(DELIBERATE_MISSES), (
        "a term is unresolved without a documented reason, or a pinned miss now resolves "
        f"(unresolved: {sorted(unresolved)})"
    )
    assert skill_share >= COVERAGE_FLOOR, (
        f"only {skill_share:.1%} of the corpus's skill terms resolve (gate {COVERAGE_FLOOR:.0%})"
    )


def test_every_pinned_miss_still_misses(canonicaliser: Canonicaliser) -> None:
    """If a pinned miss starts resolving, the reason is stale and must be revisited."""
    still_missing = {term for term in DELIBERATE_MISSES if canonicaliser.canonicalise(term) is None}
    assert still_missing == set(DELIBERATE_MISSES)


def test_the_priority_skills_are_rows(canonicaliser: Canonicaliser) -> None:
    priority = {
        "nodejs": "nodejs",
        ".NET": "dotnet",
        "Oracle": "oracle-database",
        "RabbitMQ": "rabbitmq",
        "Airbyte": "airbyte",
        "Jira": "jira",
        "Pydantic": "pydantic",
        "Alembic": "alembic",
        "SQLAlchemy": "sqlalchemy",
    }

    for term, skill in priority.items():
        hit = canonicaliser.canonicalise(term)
        assert hit is not None, term
        assert hit.skill == skill, (term, hit.skill)

    row = next(row for row in build_catalog() if row["skill"] == "nodejs")
    assert {"node", "node.js", "node js", "node 18", "node 20"} <= set(row["aliases"])

    catalog = {entry["skill"]: entry for entry in build_catalog()}
    assert "nodejs" in catalog["express"]["prereqs"]
    assert "nodejs" in catalog["nestjs"]["prereqs"]
