"""The catalogue itself: committed data, no network, no model call.

Canonical names are lowercase and hyphenated (`postgresql`, `amazon-web-services`); `display_name`
is the pretty form. Aliases are every spelling a CV or a JD actually uses — with embeddings off
(`AD-007b`) they are the whole fuzzy signal, so a skill without aliases can only be found by an
exact string.

`importance` orders the report: rare, load-bearing skills sit near 0.9, broad context skills near
0.35, and `docs/API.md` §4 shows it on every gap. It is **not** part of the score's arithmetic —
`docs/PLAN.md` §5 weights coverage, nice-to-haves, experience and the certificate gate only, and
the doc is the contract. `prereqs` must name real rows; the learning plan (T-034) walks them.
Courses and certifications are only attached where a real one is known — an invented course is
worse than no course.
"""

from typing import Any

Level = str  # beginner | intermediate | advanced
RequiredHint = str  # required | preferred


def _skill(
    skill: str,
    display_name: str,
    aliases: tuple[str, ...],
    importance: float,
    prereqs: tuple[str, ...] = (),
) -> dict[str, Any]:
    return {
        "skill": skill,
        "display_name": display_name,
        "aliases": list(aliases),
        "importance": importance,
        "prereqs": list(prereqs),
    }


def _course(
    name: str,
    provider: str,
    url: str,
    hours: float,
    price_usd: float,
    level: Level,
) -> dict[str, Any]:
    return {
        "name": name,
        "provider": provider,
        "url": url,
        "hours": hours,
        "price_usd": price_usd,
        "free": price_usd == 0,
        "level": level,
    }


def _cert(
    name: str,
    issuer: str,
    url: str,
    validity_months: int | None = None,
    required_hint: RequiredHint = "preferred",
) -> dict[str, Any]:
    return {
        "name": name,
        "issuer": issuer,
        "required_hint": required_hint,
        "url": url,
        "validity_months": validity_months,
    }


LANGUAGES: list[dict[str, Any]] = [
    _skill("python", "Python", ("py", "python3", "python 3"), 0.95),
    _skill(
        "javascript",
        "JavaScript",
        ("js", "ecmascript", "es6", "es2015", "vanilla js"),
        0.95,
    ),
    _skill("typescript", "TypeScript", ("ts", "type script"), 0.9),
    _skill("java", "Java", ("java se", "java 17", "jdk"), 0.9),
    _skill("csharp", "C#", ("c#", "c sharp", "csharp dotnet"), 0.85),
    _skill("go", "Go", ("golang", "go lang"), 0.85),
    _skill("rust", "Rust", ("rustlang", "rust lang"), 0.75),
    _skill("ruby", "Ruby", ("ruby lang", "ruby on rails language"), 0.7),
    _skill("php", "PHP", ("php7", "php 8"), 0.7),
    _skill("kotlin", "Kotlin", ("kotlin jvm", "kt"), 0.7),
    _skill("swift", "Swift", ("swift language", "swift 5"), 0.7),
    _skill("scala", "Scala", ("scala lang", "scala 3"), 0.6),
    _skill("c", "C", ("ansi c", "c language"), 0.75),
    _skill("cpp", "C++", ("c++", "cplusplus", "c plus plus"), 0.8),
    _skill("r", "R", ("r language", "rlang", "rstudio"), 0.7),
    _skill("matlab", "MATLAB", ("mat lab", "matlab scripting"), 0.5),
    _skill(
        "bash",
        "Bash",
        ("shell scripting", "bash scripting", "shell script", "sh", "bourne again shell"),
        0.8,
    ),
    _skill("powershell", "PowerShell", ("pwsh", "ps1"), 0.6),
    _skill("sql", "SQL", ("structured query language", "ansi sql"), 0.95),
    _skill("html", "HTML", ("html5", "hypertext markup language"), 0.8),
    _skill("css", "CSS", ("css3", "cascading style sheets"), 0.8),
    _skill("sass", "Sass", ("scss", "syntactically awesome style sheets"), 0.55),
    _skill("perl", "Perl", ("perl5", "perl script"), 0.35),
    _skill("elixir", "Elixir", ("elixir lang", "phoenix elixir"), 0.45),
    _skill("lua", "Lua", ("lua lang", "lua script"), 0.4),
    _skill("dart", "Dart", ("dart lang", "dart 3"), 0.55),
    _skill("groovy", "Groovy", ("apache groovy", "groovy script"), 0.4),
    _skill("haskell", "Haskell", ("haskell lang", "ghc"), 0.35),
]

FRONTEND: list[dict[str, Any]] = [
    _skill("react", "React", ("reactjs", "react.js", "react 18"), 0.9, ("javascript",)),
    _skill("nextjs", "Next.js", ("next.js", "next js", "nextjs 14"), 0.8, ("react",)),
    _skill("vue", "Vue.js", ("vuejs", "vue.js", "vue 3"), 0.75, ("javascript",)),
    _skill("nuxt", "Nuxt", ("nuxtjs", "nuxt.js"), 0.5, ("vue",)),
    _skill("angular", "Angular", ("angularjs", "angular 2+", "angular cli"), 0.65, ("typescript",)),
    _skill("svelte", "Svelte", ("sveltejs", "svelte.js"), 0.45, ("javascript",)),
    _skill("sveltekit", "SvelteKit", ("svelte kit",), 0.4, ("svelte",)),
    _skill("redux", "Redux", ("reduxjs", "redux toolkit"), 0.6, ("react",)),
    _skill("tailwind-css", "Tailwind CSS", ("tailwind", "tailwindcss"), 0.7, ("css",)),
    _skill("bootstrap", "Bootstrap", ("bootstrap 5", "twitter bootstrap"), 0.55, ("css",)),
    _skill("material-ui", "Material UI", ("mui", "material ui"), 0.5, ("react",)),
    _skill("webpack", "webpack", ("webpack 5", "webpackjs"), 0.55, ("javascript",)),
    _skill("vite", "Vite", ("vitejs", "vite build"), 0.55, ("javascript",)),
    _skill("babel", "Babel", ("babeljs", "babel compiler"), 0.4, ("javascript",)),
    _skill("storybook", "Storybook", ("storybookjs", "story book"), 0.45, ("react",)),
    _skill(
        "web-accessibility",
        "Web Accessibility",
        ("a11y", "accessibility", "wcag"),
        0.6,
    ),
    _skill(
        "responsive-design",
        "Responsive Design",
        ("responsive web design", "mobile-first design"),
        0.55,
        ("css",),
    ),
    _skill("d3js", "D3.js", ("d3", "d3.js", "d3 js"), 0.45, ("javascript",)),
    _skill("threejs", "Three.js", ("three.js", "three js"), 0.4, ("javascript",)),
    _skill(
        "pwa",
        "Progressive Web Apps",
        ("progressive web app", "installable web app"),
        0.45,
    ),
]

BACKEND: list[dict[str, Any]] = [
    _skill("rest-api", "REST APIs", ("rest", "restful", "rest api", "restful api"), 0.9),
    _skill("graphql", "GraphQL", ("gql", "graph ql"), 0.7),
    _skill("grpc", "gRPC", ("google rpc", "grpc api"), 0.55),
    _skill("fastapi", "FastAPI", ("fast api", "fastapi framework"), 0.8, ("python",)),
    _skill("django", "Django", ("django framework", "django rest framework"), 0.75, ("python",)),
    _skill("flask", "Flask", ("flask framework", "flask api"), 0.65, ("python",)),
    _skill("express", "Express", ("expressjs", "express.js"), 0.7, ("javascript", "nodejs")),
    _skill("nestjs", "NestJS", ("nest.js", "nest js"), 0.55, ("typescript", "nodejs")),
    _skill("spring-boot", "Spring Boot", ("springboot", "spring framework"), 0.75, ("java",)),
    _skill(
        "aspnet-core",
        "ASP.NET Core",
        ("asp.net core", "asp net core", "aspnet"),
        0.65,
        ("csharp",),
    ),
    _skill("rails", "Ruby on Rails", ("ruby on rails", "ror"), 0.6, ("ruby",)),
    _skill("laravel", "Laravel", ("laravel php", "laravel framework"), 0.55, ("php",)),
    _skill(
        "microservices",
        "Microservices",
        ("micro services", "microservice architecture"),
        0.8,
    ),
    _skill(
        "message-queues",
        "Message Queues",
        # T-060: the SQS spelling a CV writes — the managed queue service is the skill.
        ("message queue", "mq", "message broker", "sqs", "amazon sqs"),
        0.65,
    ),
    _skill("websockets", "WebSockets", ("websocket", "ws socket"), 0.55),
    _skill("oauth2", "OAuth 2", ("oauth 2", "oauth 2.0", "oauth"), 0.65),
    _skill("jwt", "JWT", ("json web token", "json web tokens"), 0.55),
    _skill("api-design", "API Design", ("api design", "api architecture"), 0.7, ("rest-api",)),
    _skill("caching", "Caching", ("cache", "caching strategies"), 0.65),
    _skill("rate-limiting", "Rate Limiting", ("rate limit", "throttling"), 0.45),
    _skill(
        "background-jobs",
        "Background Jobs",
        ("job queue", "task queue", "background workers"),
        0.55,
    ),
    _skill(
        "event-driven-architecture",
        "Event-Driven Architecture",
        # T-060: SNS and EventBridge are how a CV says "event-driven" on AWS.
        ("event driven architecture", "eda", "sns", "amazon sns", "eventbridge", "aws eventbridge"),
        0.6,
    ),
]

DATABASES: list[dict[str, Any]] = [
    _skill(
        "postgresql",
        "PostgreSQL",
        ("postgres", "psql", "pgsql", "postgre sql", "postgres 16"),
        0.9,
        ("sql",),
    ),
    _skill("mysql", "MySQL", ("my sql", "mariadb"), 0.8, ("sql",)),
    _skill("sqlite", "SQLite", ("sql lite", "sqlite3"), 0.55, ("sql",)),
    _skill(
        "sql-server",
        "SQL Server",
        ("mssql", "microsoft sql server", "t-sql"),
        0.7,
        ("sql",),
    ),
    _skill(
        "oracle-database",
        "Oracle Database",
        ("oracle", "oracle db", "oracle sql"),
        0.55,
        ("sql",),
    ),
    _skill("mongodb", "MongoDB", ("mongo", "mongodb atlas"), 0.75),
    _skill("redis", "Redis", ("redis cache", "redis db", "redis server"), 0.8),
    _skill("cassandra", "Cassandra", ("apache cassandra", "cassandra db"), 0.5),
    _skill(
        "dynamodb",
        "DynamoDB",
        ("amazon dynamodb", "aws dynamodb"),
        0.6,
        ("amazon-web-services",),
    ),
    _skill(
        "elasticsearch",
        "Elasticsearch",
        # T-060: OpenSearch is the fork; the CV is naming the skill.
        ("elastic search", "elastic search engine", "opensearch", "aws opensearch"),
        0.7,
    ),
    _skill("neo4j", "Neo4j", ("neo 4j", "graph database neo4j"), 0.4),
    _skill("cockroachdb", "CockroachDB", ("cockroach db", "cockroach sql"), 0.35),
    _skill("snowflake", "Snowflake", ("snowflake db", "snowflake data cloud"), 0.7, ("sql",)),
    _skill(
        "bigquery",
        "BigQuery",
        ("google bigquery", "bq"),
        0.7,
        ("google-cloud-platform",),
    ),
    _skill(
        "redshift",
        "Redshift",
        ("amazon redshift", "aws redshift"),
        0.55,
        ("amazon-web-services",),
    ),
    _skill("clickhouse", "ClickHouse", ("click house", "clickhouse db"), 0.45),
    _skill("duckdb", "DuckDB", ("duck db", "duckdb sql"), 0.35),
    _skill("memcached", "Memcached", ("mem cache", "memcached server"), 0.35),
    _skill("firebase", "Firebase", ("firebase firestore", "firestore"), 0.5),
    _skill("supabase", "Supabase", ("supa base", "supabase db"), 0.4),
    _skill("prisma", "Prisma", ("prisma orm", "prisma client"), 0.5, ("typescript",)),
    _skill("sqlalchemy", "SQLAlchemy", ("sql alchemy", "sqlalchemy orm"), 0.65, ("python",)),
    _skill(
        "database-design",
        "Database Design",
        ("db design", "schema design"),
        0.85,
        ("sql",),
    ),
    _skill(
        "normalization",
        "Normalization",
        ("database normalization", "normal forms"),
        0.5,
        ("database-design",),
    ),
    _skill("indexing", "Indexing", ("db index", "database indexes"), 0.6, ("database-design",)),
    _skill(
        "transactions",
        "Transactions",
        ("acid", "db transactions"),
        0.6,
        ("database-design",),
    ),
    _skill(
        "query-optimization",
        "Query Optimization",
        ("query tuning", "sql tuning"),
        0.65,
        ("sql",),
    ),
]

DATA_ENGINEERING: list[dict[str, Any]] = [
    _skill("airflow", "Apache Airflow", ("apache airflow", "air flow"), 0.7, ("python",)),
    _skill("dbt", "dbt", ("data build tool", "dbt labs"), 0.7, ("sql",)),
    _skill("apache-spark", "Apache Spark", ("spark", "spark cluster"), 0.7),
    _skill("pyspark", "PySpark", ("py spark", "spark python"), 0.6, ("apache-spark",)),
    _skill("kafka", "Apache Kafka", ("apache kafka", "kafka streams"), 0.75),
    _skill("flink", "Apache Flink", ("apache flink", "flink sql"), 0.45),
    _skill("hadoop", "Hadoop", ("apache hadoop", "hdfs"), 0.45),
    _skill("hive", "Apache Hive", ("apache hive", "hive sql"), 0.4),
    _skill("trino", "Trino", ("presto", "prestodb", "trino sql"), 0.4),
    _skill(
        "databricks",
        "Databricks",
        ("databricks lakehouse", "databricks sql"),
        0.6,
        ("apache-spark",),
    ),
    _skill("etl", "ETL", ("extract transform load", "etl pipeline", "glue", "aws glue"), 0.75),
    _skill("elt", "ELT", ("extract load transform", "elt pipeline"), 0.6),
    _skill("data-warehouse", "Data Warehouse", ("dwh", "data warehousing"), 0.7),
    _skill("data-lake", "Data Lake", ("data lakehouse", "lakehouse"), 0.6),
    _skill(
        "data-modeling",
        "Data Modeling",
        ("dimensional modeling", "star schema"),
        0.65,
        ("data-warehouse",),
    ),
    _skill(
        "data-pipeline",
        "Data Pipelines",
        # T-060: the orchestrators a CV names for the same skill.
        (
            "data pipelines",
            "pipeline orchestration",
            "step functions",
            "aws step functions",
            "azure data factory",
            "adf",
        ),
        0.7,
    ),
    _skill("data-quality", "Data Quality", ("data validation", "data testing"), 0.6),
    _skill("parquet", "Parquet", ("apache parquet", "parquet file"), 0.45),
    _skill("avro", "Avro", ("apache avro", "avro schema"), 0.35),
    _skill(
        "delta-lake", "Delta Lake", ("delta lakehouse", "delta tables"), 0.45, ("apache-spark",)
    ),
    _skill("iceberg", "Apache Iceberg", ("apache iceberg", "iceberg tables"), 0.45),
    _skill("dagster", "Dagster", ("dagster io", "dagster cloud"), 0.35, ("python",)),
    _skill("prefect", "Prefect", ("prefect io", "prefect cloud"), 0.35, ("python",)),
    _skill(
        "amazon-athena",
        "Amazon Athena",
        ("aws athena", "athena query"),
        0.4,
        ("amazon-web-services",),
    ),
    _skill(
        "google-dataflow",
        "Google Dataflow",
        ("dataflow", "apache beam"),
        0.35,
        ("google-cloud-platform",),
    ),
    _skill(
        "stream-processing",
        "Stream Processing",
        # T-060: Kinesis is a stream processor; a CV naming it names the skill.
        ("stream processing", "real-time data", "kinesis", "amazon kinesis"),
        0.55,
        ("kafka",),
    ),
]

ANALYTICS: list[dict[str, Any]] = [
    _skill("pandas", "pandas", ("pandas dataframe", "pd dataframe"), 0.85, ("python",)),
    _skill("numpy", "NumPy", ("np", "num py"), 0.8, ("python",)),
    _skill("matplotlib", "Matplotlib", ("mat plot lib", "pyplot"), 0.65, ("python",)),
    _skill("seaborn", "Seaborn", ("sea born", "seaborn plots"), 0.5, ("matplotlib",)),
    _skill("plotly", "Plotly", ("plot ly", "plotly dash"), 0.5),
    _skill("tableau", "Tableau", ("tableau desktop", "tableau public"), 0.65),
    _skill("power-bi", "Power BI", ("powerbi", "power bi desktop"), 0.6),
    _skill("looker", "Looker", ("looker studio", "google looker"), 0.45),
    _skill("superset", "Apache Superset", ("apache superset", "superset bi"), 0.35),
    _skill("metabase", "Metabase", ("metabase bi", "metabase analytics"), 0.3),
    _skill("google-analytics", "Google Analytics", ("ga4", "google analytics 4"), 0.4),
    _skill("excel", "Excel", ("microsoft excel", "spreadsheets", "advanced excel"), 0.65),
    _skill("statistics", "Statistics", ("stats", "statistical analysis"), 0.75),
    _skill("ab-testing", "A/B Testing", ("a/b testing", "split testing"), 0.55, ("statistics",)),
    _skill(
        "cohort-analysis",
        "Cohort Analysis",
        ("cohort analysis", "retention analysis"),
        0.4,
        ("statistics",),
    ),
    _skill(
        "time-series-analysis",
        "Time-Series Analysis",
        ("time series analysis", "time series"),
        0.5,
        ("statistics",),
    ),
    _skill(
        "data-visualization",
        "Data Visualization",
        ("dataviz", "data viz"),
        0.7,
    ),
    _skill("jupyter", "Jupyter", ("jupyter notebook", "ipython"), 0.55, ("python",)),
    _skill("streamlit", "Streamlit", ("stream lit", "streamlit app"), 0.4, ("python",)),
    _skill(
        "data-cleaning",
        "Data Cleaning",
        ("data wrangling", "data munging"),
        0.7,
        ("pandas",),
    ),
]

MACHINE_LEARNING: list[dict[str, Any]] = [
    _skill(
        "machine-learning", "Machine Learning", ("ml", "machine learning"), 0.9, ("statistics",)
    ),
    _skill(
        "deep-learning",
        "Deep Learning",
        ("dl", "neural networks"),
        0.8,
        ("machine-learning",),
    ),
    _skill(
        "scikit-learn", "scikit-learn", ("sklearn", "scikit learn"), 0.75, ("machine-learning",)
    ),
    _skill("tensorflow", "TensorFlow", ("tf", "tensor flow"), 0.7, ("deep-learning",)),
    _skill("pytorch", "PyTorch", ("py torch", "torch"), 0.75, ("deep-learning",)),
    _skill("keras", "Keras", ("keras io", "keras api"), 0.5, ("tensorflow",)),
    _skill("xgboost", "XGBoost", ("xgb", "xg boost"), 0.55, ("machine-learning",)),
    _skill("lightgbm", "LightGBM", ("lgbm", "light gbm"), 0.4, ("machine-learning",)),
    _skill("catboost", "CatBoost", ("cat boost", "catboost model"), 0.35, ("machine-learning",)),
    _skill(
        "natural-language-processing",
        "Natural Language Processing",
        ("nlp", "text mining"),
        0.7,
        ("machine-learning",),
    ),
    _skill(
        "computer-vision",
        "Computer Vision",
        ("image recognition", "vision models"),
        0.6,
        ("deep-learning",),
    ),
    _skill(
        "reinforcement-learning",
        "Reinforcement Learning",
        ("rl", "reinforcement learning"),
        0.45,
        ("machine-learning",),
    ),
    _skill("mlops", "MLOps", ("ml ops", "machine learning operations"), 0.6, ("machine-learning",)),
    _skill("mlflow", "MLflow", ("ml flow", "mlflow tracking"), 0.45, ("mlops",)),
    _skill(
        "feature-engineering",
        "Feature Engineering",
        ("feature engineering", "feature selection"),
        0.6,
        ("pandas",),
    ),
    _skill(
        "model-evaluation",
        "Model Evaluation",
        ("model metrics", "model validation"),
        0.55,
        ("machine-learning",),
    ),
    _skill(
        "transformers",
        "Transformers",
        ("transformer models", "attention models"),
        0.6,
        ("deep-learning",),
    ),
    _skill(
        "hugging-face",
        "Hugging Face",
        ("huggingface", "hf transformers"),
        0.55,
        ("transformers",),
    ),
    _skill("langchain", "LangChain", ("lang chain", "langchain framework"), 0.5, ("python",)),
    _skill("openai-api", "OpenAI API", ("openai", "gpt api"), 0.55),
    _skill("prompt-engineering", "Prompt Engineering", ("prompt design", "prompting"), 0.6),
    _skill(
        "retrieval-augmented-generation",
        "Retrieval-Augmented Generation",
        ("rag", "retrieval augmented generation"),
        0.55,
        ("langchain",),
    ),
    _skill(
        "vector-databases",
        "Vector Databases",
        ("vector db", "vector store", "embedding store"),
        0.5,
    ),
    _skill(
        "recommender-systems",
        "Recommender Systems",
        ("recommendation systems", "recsys"),
        0.4,
        ("machine-learning",),
    ),
    _skill(
        "time-series-forecasting",
        "Time-Series Forecasting",
        ("forecasting", "demand forecasting"),
        0.45,
        ("statistics",),
    ),
]

CLOUD: list[dict[str, Any]] = [
    _skill(
        "amazon-web-services",
        "Amazon Web Services",
        ("aws", "amazon aws", "amazon web services", "amazon cloud"),
        0.9,
    ),
    _skill("azure", "Microsoft Azure", ("microsoft azure", "ms azure"), 0.85),
    _skill("google-cloud-platform", "Google Cloud Platform", ("gcp", "google cloud"), 0.85),
    _skill("ec2", "Amazon EC2", ("amazon ec2", "aws ec2"), 0.6, ("amazon-web-services",)),
    _skill(
        "s3",
        "Amazon S3",
        ("amazon s3", "aws s3", "simple storage service"),
        0.65,
        ("amazon-web-services",),
    ),
    _skill("lambda", "AWS Lambda", ("aws lambda", "amazon lambda"), 0.6, ("amazon-web-services",)),
    _skill(
        "azure-functions",
        "Azure Functions",
        ("azure function apps", "azure functions"),
        0.45,
        ("azure",),
    ),
    _skill(
        "cloud-run", "Cloud Run", ("google cloud run", "cloud run"), 0.4, ("google-cloud-platform",)
    ),
    _skill(
        "eks",
        "Amazon EKS",
        ("elastic kubernetes service", "aws eks"),
        0.5,
        ("kubernetes", "amazon-web-services"),
    ),
    _skill("gke", "Google GKE", ("google kubernetes engine", "gke cluster"), 0.45, ("kubernetes",)),
    _skill("aks", "Azure AKS", ("azure kubernetes service", "aks cluster"), 0.45, ("kubernetes",)),
    _skill("serverless", "Serverless", ("serverless architecture", "faas"), 0.65),
    _skill(
        "cloudformation",
        "CloudFormation",
        ("aws cloudformation", "cfn"),
        0.5,
        ("amazon-web-services",),
    ),
    _skill(
        "cdk",
        "AWS CDK",
        ("aws cdk", "cloud development kit"),
        0.4,
        ("amazon-web-services",),
    ),
    _skill(
        "iam",
        "IAM",
        # T-060: the access-control models a CV names for this skill.
        ("identity and access management", "aws iam", "rbac", "role based access control", "scim"),
        0.6,
    ),
    _skill(
        "cloud-security",
        "Cloud Security",
        # T-060: the AWS audit and threat-detection services a CV lists for cloud security.
        (
            "cloud security",
            "cloudsec",
            "cloudtrail",
            "aws cloudtrail",
            "guardduty",
            "aws guardduty",
        ),
        0.65,
        ("iam",),
    ),
    _skill(
        "cloud-cost-optimization",
        "Cloud Cost Optimization",
        ("finops", "cost optimization"),
        0.45,
    ),
    _skill("multi-cloud", "Multi-Cloud", ("multicloud", "hybrid cloud"), 0.4),
]

DEVOPS: list[dict[str, Any]] = [
    _skill("docker", "Docker", ("docker engine", "containerization"), 0.9),
    _skill(
        "kubernetes",
        "Kubernetes",
        # T-060: OpenShift is a Kubernetes distribution — the CV is naming the skill.
        ("k8s", "kube", "openshift", "red hat openshift"),
        0.9,
        ("docker",),
    ),
    _skill(
        "docker-compose", "Docker Compose", ("docker compose", "compose files"), 0.6, ("docker",)
    ),
    _skill("helm", "Helm", ("helm charts", "helm 3"), 0.55, ("kubernetes",)),
    _skill("argocd", "Argo CD", ("argo cd", "argo gitops"), 0.4, ("kubernetes",)),
    _skill("jenkins", "Jenkins", ("jenkins ci", "jenkins pipeline"), 0.55),
    _skill("github-actions", "GitHub Actions", ("gh actions", "actions workflow"), 0.6),
    _skill("gitlab-ci", "GitLab CI", ("gitlab ci/cd", "gitlab pipelines"), 0.5),
    _skill("circleci", "CircleCI", ("circle ci", "circleci pipeline"), 0.4),
    _skill("terraform", "Terraform", ("hashicorp terraform", "terraform modules"), 0.75),
    _skill("ansible", "Ansible", ("ansible playbooks", "ansible automation"), 0.6),
    _skill("puppet", "Puppet", ("puppet labs", "puppet manifests"), 0.3),
    _skill("chef", "Chef", ("chef infra", "chef cookbooks"), 0.3),
    _skill(
        "prometheus",
        "Prometheus",
        # T-060: Thanos is the long-term Prometheus store; the skill is the metrics stack.
        ("prom", "prometheus metrics", "thanos"),
        0.6,
        ("kubernetes",),
    ),
    _skill("grafana", "Grafana", ("grafana dashboards", "grafana labs"), 0.6),
    _skill("opentelemetry", "OpenTelemetry", ("otel", "open telemetry"), 0.45),
    _skill("datadog", "Datadog", ("data dog", "datadog monitoring"), 0.4),
    _skill(
        "elk-stack",
        "ELK Stack",
        # T-060: Logstash is the L in ELK; a CV names it as the log pipeline skill.
        ("elastic stack", "elk", "kibana", "logstash"),
        0.45,
        ("elasticsearch",),
    ),
    _skill("nginx", "NGINX", ("engine x", "nginx server"), 0.65),
    _skill("apache-http-server", "Apache HTTP Server", ("httpd", "apache web server"), 0.45),
    _skill("linux", "Linux", ("gnu/linux", "unix"), 0.9),
    _skill("systemd", "systemd", ("system d", "systemctl"), 0.35, ("linux",)),
    _skill(
        "ci-cd",
        "CI/CD",
        # T-060: the CI services and release patterns a CV writes are the skill.
        (
            "ci/cd",
            "continuous integration",
            "continuous delivery",
            "continuous deployment",
            "azure devops",
            "azure pipelines",
            "travis",
            "travis ci",
            "buildkite",
            "blue-green deployment",
            "canary releases",
            "canary deployment",
            "feature flags",
            "feature toggles",
        ),
        0.85,
    ),
    _skill(
        "site-reliability-engineering",
        "Site Reliability Engineering",
        # T-060: the SRE vocabulary a CV writes: objectives, budgets, incident practice.
        (
            "sre",
            "reliability engineering",
            "incident response",
            "runbook",
            "runbooks",
            "slo",
            "service level objective",
            "sli",
            "service level indicator",
            "error budget",
            "postmortem",
            "post-mortem",
            "chaos engineering",
            "chaos testing",
        ),
        0.55,
        ("linux",),
    ),
    _skill("load-balancing", "Load Balancing", ("load balancer", "haproxy"), 0.5, ("linux",)),
    _skill("service-mesh", "Service Mesh", ("istio", "linkerd"), 0.4, ("kubernetes",)),
    _skill("vault", "HashiCorp Vault", ("hashicorp vault", "vault secrets"), 0.45),
]

TESTING: list[dict[str, Any]] = [
    _skill(
        "unit-testing",
        "Unit Testing",
        # T-060: the runners a CV names for unit tests.
        ("unit tests", "unit test", "vitest", "mocha"),
        0.85,
    ),
    _skill(
        "integration-testing", "Integration Testing", ("integration tests", "integration test"), 0.8
    ),
    _skill("end-to-end-testing", "End-to-End Testing", ("e2e testing", "e2e tests"), 0.7),
    _skill(
        "test-driven-development",
        "Test-Driven Development",
        ("tdd", "test driven development"),
        0.6,
        ("unit-testing",),
    ),
    _skill(
        "behavior-driven-development",
        "Behavior-Driven Development",
        ("bdd", "behaviour driven development"),
        0.4,
        ("test-driven-development",),
    ),
    _skill("pytest", "pytest", ("py test", "pytest fixtures"), 0.65, ("python",)),
    _skill("junit", "JUnit", ("junit 5", "junit tests"), 0.5, ("java",)),
    _skill("jest", "Jest", ("jestjs", "jest tests"), 0.55, ("javascript",)),
    _skill("cypress", "Cypress", ("cypress io", "cypress tests"), 0.5, ("javascript",)),
    _skill(
        "playwright",
        "Playwright",
        ("playwright testing", "playwright tests"),
        0.55,
        ("typescript",),
    ),
    _skill("selenium", "Selenium", ("selenium webdriver", "selenium grid"), 0.5),
    _skill("mockito", "Mockito", ("mock ito", "mockito mocks"), 0.35, ("java",)),
    _skill(
        "load-testing",
        "Load Testing",
        ("performance testing", "k6", "jmeter"),
        0.5,
        ("end-to-end-testing",),
    ),
    _skill(
        "contract-testing",
        "Contract Testing",
        ("consumer-driven contracts", "pact"),
        0.35,
        ("integration-testing",),
    ),
    _skill("api-testing", "API Testing", ("api tests", "postman tests"), 0.55, ("rest-api",)),
    _skill(
        "accessibility-testing",
        "Accessibility Testing",
        ("a11y testing", "wcag testing"),
        0.35,
        ("web-accessibility",),
    ),
]

SECURITY: list[dict[str, Any]] = [
    _skill(
        "application-security",
        "Application Security",
        ("appsec", "app security"),
        0.8,
    ),
    _skill(
        "owasp-top-10",
        "OWASP Top 10",
        ("owasp", "owasp top ten"),
        0.6,
        ("application-security",),
    ),
    _skill("cryptography", "Cryptography", ("crypto", "encryption"), 0.6),
    # T-060: mTLS is the mutual-authentication spelling a CV writes.
    _skill(
        "tls", "TLS", ("ssl", "ssl/tls", "https", "mtls", "mutual tls"), 0.55, ("cryptography",)
    ),
    _skill("saml", "SAML", ("saml 2.0", "security assertion markup language"), 0.35),
    _skill("openid-connect", "OpenID Connect", ("oidc", "open id connect"), 0.4, ("oauth2",)),
    _skill(
        "penetration-testing",
        "Penetration Testing",
        ("pentesting", "pen testing"),
        0.5,
        ("application-security",),
    ),
    _skill(
        "vulnerability-scanning",
        "Vulnerability Scanning",
        # T-060: the artifact and code scanning acronyms a security CV writes.
        ("vulnerability scanner", "vuln scanning", "sbom", "sast", "dast"),
        0.45,
        ("application-security",),
    ),
    _skill(
        "secrets-management",
        "Secrets Management",
        # T-060: Secrets Manager and KMS are how a CV names this skill on AWS.
        (
            "secret management",
            "secrets vault",
            "secrets manager",
            "aws secrets manager",
            "kms",
            "aws kms",
        ),
        0.5,
        ("vault",),
    ),
    _skill("zero-trust", "Zero Trust", ("zero trust architecture", "zta"), 0.4),
    _skill("network-security", "Network Security", ("netsec", "network defence"), 0.55),
    _skill("web-application-firewall", "Web Application Firewall", ("waf", "waf rules"), 0.4),
    _skill(
        "secure-coding",
        "Secure Coding",
        ("secure code review", "secure sdlc"),
        0.6,
        ("application-security",),
    ),
    _skill(
        "gdpr",
        "GDPR",
        ("general data protection regulation", "data privacy"),
        0.4,
    ),
    _skill(
        "threat-modeling",
        "Threat Modeling",
        ("threat model", "stride"),
        0.45,
        ("application-security",),
    ),
    _skill("soc2", "SOC 2", ("soc 2", "soc ii"), 0.3),
]

MOBILE: list[dict[str, Any]] = [
    _skill("android", "Android", ("android sdk", "android development"), 0.6, ("kotlin",)),
    _skill("ios", "iOS", ("ios development", "iphone apps"), 0.6, ("swift",)),
    _skill("react-native", "React Native", ("react native", "rn apps"), 0.55, ("react",)),
    _skill("flutter", "Flutter", ("flutter sdk", "flutter apps"), 0.55, ("dart",)),
    _skill("swiftui", "SwiftUI", ("swift ui", "swiftui views"), 0.4, ("swift",)),
    _skill(
        "jetpack-compose", "Jetpack Compose", ("jetpack compose", "compose ui"), 0.4, ("kotlin",)
    ),
    _skill("xamarin", "Xamarin", ("xamarin forms", "xamarin apps"), 0.25, ("csharp",)),
    _skill("ionic", "Ionic", ("ionic framework", "ionic apps"), 0.3, ("javascript",)),
    _skill("capacitor", "Capacitor", ("capacitor js", "capacitor plugins"), 0.2),
    _skill("mobile-testing", "Mobile Testing", ("app testing", "mobile qa"), 0.3, ("android",)),
]

SYSTEMS: list[dict[str, Any]] = [
    _skill("operating-systems", "Operating Systems", ("os", "operating systems"), 0.7),
    _skill(
        "computer-networks",
        "Computer Networks",
        ("networking", "computer networking"),
        0.65,
    ),
    _skill("tcp-ip", "TCP/IP", ("tcp/ip", "tcp ip"), 0.55, ("computer-networks",)),
    _skill("http", "HTTP", ("http/1.1", "http2"), 0.6, ("computer-networks",)),
    _skill("dns", "DNS", ("domain name system", "dns records"), 0.45, ("computer-networks",)),
    _skill("concurrency", "Concurrency", ("concurrent programming", "parallelism"), 0.75),
    _skill(
        "multithreading",
        "Multithreading",
        ("multi-threading", "threads"),
        0.65,
        ("concurrency",),
    ),
    _skill(
        "async-programming",
        "Async Programming",
        ("async/await", "asynchronous programming", "asyncio"),
        0.7,
        ("concurrency",),
    ),
    _skill(
        "memory-management",
        "Memory Management",
        ("memory allocation", "garbage collection"),
        0.5,
        ("operating-systems",),
    ),
    _skill(
        "unix-shell",
        "Unix Shell",
        ("shell", "command line", "terminal"),
        0.7,
        ("linux",),
    ),
    _skill("git", "Git", ("git scm", "git version control"), 0.9),
    _skill("github", "GitHub", ("github.com", "github platform"), 0.65, ("git",)),
    _skill("gitlab", "GitLab", ("gitlab.com", "gitlab platform"), 0.4, ("git",)),
    _skill(
        "version-control",
        "Version Control",
        # T-060: the branching practice a CV writes under version control.
        ("vcs", "source control", "trunk based development"),
        0.75,
        ("git",),
    ),
    _skill(
        "code-review",
        "Code Review",
        ("code reviews", "pull request review"),
        0.6,
        ("version-control",),
    ),
]

PRACTICES: list[dict[str, Any]] = [
    _skill("agile", "Agile", ("agile methodology", "agile development"), 0.7),
    _skill("scrum", "Scrum", ("scrum framework", "scrum ceremonies"), 0.65, ("agile",)),
    _skill("kanban", "Kanban", ("kanban board", "kanban flow"), 0.45, ("agile",)),
    _skill(
        "domain-driven-design",
        "Domain-Driven Design",
        ("ddd", "domain driven design"),
        0.4,
        ("system-design",),
    ),
    _skill("clean-code", "Clean Code", ("clean code practices", "readable code"), 0.6),
    _skill("solid-principles", "SOLID Principles", ("solid", "solid principles"), 0.55),
    _skill(
        "design-patterns",
        "Design Patterns",
        ("gof patterns", "software design patterns"),
        0.6,
    ),
    _skill("refactoring", "Refactoring", ("code refactoring", "refactor"), 0.6, ("clean-code",)),
    _skill("pair-programming", "Pair Programming", ("pair programming", "mob programming"), 0.4),
    _skill(
        "technical-documentation",
        "Technical Documentation",
        ("tech writing", "documentation"),
        0.6,
    ),
    _skill(
        "system-design",
        "System Design",
        ("systems design", "system architecture"),
        0.85,
        ("computer-networks",),
    ),
    _skill(
        "distributed-systems",
        "Distributed Systems",
        ("distributed computing", "distributed architecture"),
        0.8,
        ("computer-networks",),
    ),
    _skill(
        "event-sourcing",
        "Event Sourcing",
        ("event sourcing", "append-only events"),
        0.35,
        ("event-driven-architecture",),
    ),
    _skill(
        "cqrs",
        "CQRS",
        ("command query responsibility segregation", "cqrs pattern"),
        0.35,
        ("event-driven-architecture",),
    ),
    _skill(
        "observability",
        "Observability",
        # T-060: the metrics/logs/traces products a CV lists for this skill.
        (
            "observability engineering",
            "monitoring",
            "cloudwatch",
            "amazon cloudwatch",
            "fluentd",
            "fluent bit",
            "loki",
            "grafana loki",
            "grafana tempo",
        ),
        0.65,
    ),
    _skill("data-structures", "Data Structures", ("data structures", "data structure"), 0.8),
    _skill(
        "algorithms",
        "Algorithms",
        ("algorithm design", "algo"),
        0.8,
        ("data-structures",),
    ),
    _skill(
        "big-o-notation",
        "Big-O Notation",
        ("big o", "complexity analysis"),
        0.5,
        ("algorithms",),
    ),
    _skill("problem-solving", "Problem Solving", ("analytical thinking", "problem analysis"), 0.5),
]

CATEGORIES: dict[str, list[dict[str, Any]]] = {
    "languages": LANGUAGES,
    "frontend": FRONTEND,
    "backend": BACKEND,
    "databases": DATABASES,
    "data-engineering": DATA_ENGINEERING,
    "analytics": ANALYTICS,
    "machine-learning": MACHINE_LEARNING,
    "cloud": CLOUD,
    "devops": DEVOPS,
    "testing": TESTING,
    "security": SECURITY,
    "mobile": MOBILE,
    "systems": SYSTEMS,
    "practices": PRACTICES,
}

#: Courses are attached only where a real, checkable one is known. Hours are the published
#: commitment; `_course` derives `free` from the price.
COURSES: dict[str, list[dict[str, Any]]] = {
    "python": [
        _course(
            "Python for Everybody",
            "University of Michigan (Coursera)",
            "https://www.coursera.org/specializations/python",
            60,
            0,
            "beginner",
        )
    ],
    "javascript": [
        _course(
            "JavaScript Algorithms and Data Structures",
            "freeCodeCamp",
            "https://www.freecodecamp.org/learn/javascript-algorithms-and-data-structures/",
            300,
            0,
            "beginner",
        )
    ],
    "react": [
        _course(
            "React - The Complete Guide",
            "Udemy",
            "https://www.udemy.com/course/react-the-complete-guide-incl-redux/",
            40,
            20,
            "intermediate",
        )
    ],
    "sql": [
        _course(
            "SQL for Data Science",
            "University of California, Davis (Coursera)",
            "https://www.coursera.org/learn/sql-for-data-science",
            20,
            0,
            "beginner",
        )
    ],
    "postgresql": [
        _course(
            "PostgreSQL for Everybody",
            "University of Michigan (Coursera)",
            "https://www.coursera.org/specializations/postgresql-for-everybody",
            40,
            0,
            "intermediate",
        )
    ],
    "mysql": [
        _course(
            "Introduction to Relational Databases (RDBMS)",
            "IBM (Coursera)",
            "https://www.coursera.org/learn/relational-databases",
            20,
            0,
            "beginner",
        )
    ],
    "mongodb": [
        _course(
            "MongoDB Basics",
            "MongoDB University",
            "https://learn.mongodb.com/courses/mongodb-basics",
            8,
            0,
            "beginner",
        )
    ],
    "redis": [
        _course(
            "Redis for Developers",
            "Redis University",
            "https://university.redis.com/",
            6,
            0,
            "beginner",
        )
    ],
    "linux": [
        _course(
            "Linux Command Line Basics",
            "Udacity",
            "https://www.udacity.com/course/linux-command-line-basics--ud595",
            6,
            0,
            "beginner",
        )
    ],
    "git": [
        _course(
            "Version Control with Git",
            "Atlassian",
            "https://www.atlassian.com/git/tutorials",
            4,
            0,
            "beginner",
        )
    ],
    "docker": [
        _course(
            "Docker 101",
            "Docker Inc.",
            "https://www.docker.com/101-tutorial/",
            5,
            0,
            "beginner",
        )
    ],
    "kubernetes": [
        _course(
            "Introduction to Kubernetes",
            "Linux Foundation (edX)",
            "https://www.edx.org/course/introduction-to-kubernetes",
            40,
            0,
            "intermediate",
        )
    ],
    "terraform": [
        _course(
            "Terraform Associate Certification Path",
            "HashiCorp Learn",
            "https://developer.hashicorp.com/terraform/tutorials/certification-003",
            15,
            0,
            "intermediate",
        )
    ],
    "github-actions": [
        _course(
            "GitHub Skills",
            "GitHub",
            "https://skills.github.com/",
            3,
            0,
            "beginner",
        )
    ],
    "amazon-web-services": [
        _course(
            "AWS Cloud Practitioner Essentials",
            "AWS Skill Builder",
            "https://explore.skillbuilder.aws/learn/course/external/view/elearning/134/aws-cloud-practitioner-essentials",
            7,
            0,
            "beginner",
        )
    ],
    "azure": [
        _course(
            "AZ-900: Microsoft Azure Fundamentals",
            "Microsoft Learn",
            "https://learn.microsoft.com/en-us/training/courses/az-900t00",
            10,
            0,
            "beginner",
        )
    ],
    "google-cloud-platform": [
        _course(
            "Google Cloud Fundamentals: Core Infrastructure",
            "Google Cloud (Coursera)",
            "https://www.coursera.org/learn/gcp-fundamentals",
            12,
            0,
            "beginner",
        )
    ],
    "machine-learning": [
        _course(
            "Machine Learning Specialization",
            "DeepLearning.AI & Stanford (Coursera)",
            "https://www.coursera.org/specializations/machine-learning-introduction",
            60,
            0,
            "beginner",
        )
    ],
    "deep-learning": [
        _course(
            "Deep Learning Specialization",
            "DeepLearning.AI (Coursera)",
            "https://www.coursera.org/specializations/deep-learning",
            120,
            0,
            "intermediate",
        )
    ],
    "scikit-learn": [
        _course(
            "Machine Learning with Python",
            "IBM (Coursera)",
            "https://www.coursera.org/learn/machine-learning-with-python",
            25,
            0,
            "intermediate",
        )
    ],
    "pytorch": [
        _course(
            "Intro to PyTorch",
            "Udacity",
            "https://www.udacity.com/course/intro-to-pytorch--ud188",
            10,
            0,
            "intermediate",
        )
    ],
    "natural-language-processing": [
        _course(
            "Natural Language Processing",
            "HSE University (Coursera)",
            "https://www.coursera.org/learn/language-processing",
            40,
            0,
            "advanced",
        )
    ],
    "pandas": [
        _course(
            "Data Analysis with Python",
            "freeCodeCamp",
            "https://www.freecodecamp.org/learn/data-analysis-with-python/",
            10,
            0,
            "beginner",
        )
    ],
    "numpy": [
        _course(
            "NumPy Tutorial",
            "freeCodeCamp",
            "https://www.freecodecamp.org/news/the-ultimate-guide-to-the-numpy-library/",
            3,
            0,
            "beginner",
        )
    ],
    "tableau": [
        _course(
            "Data Visualization with Tableau",
            "University of California, Davis (Coursera)",
            "https://www.coursera.org/specializations/data-visualization",
            40,
            0,
            "beginner",
        )
    ],
    "power-bi": [
        _course(
            "Power BI Data Analyst",
            "Microsoft Learn",
            "https://learn.microsoft.com/en-us/training/courses/pl-300t00",
            20,
            0,
            "intermediate",
        )
    ],
    "excel": [
        _course(
            "Excel Skills for Business",
            "Macquarie University (Coursera)",
            "https://www.coursera.org/specializations/excel",
            40,
            0,
            "beginner",
        )
    ],
    "statistics": [
        _course(
            "Statistics with R",
            "Duke University (Coursera)",
            "https://www.coursera.org/specializations/statistics",
            60,
            0,
            "beginner",
        )
    ],
    "kafka": [
        _course(
            "Apache Kafka 101",
            "Confluent Developer",
            "https://developer.confluent.io/courses/apache-kafka/get-started/",
            5,
            0,
            "beginner",
        )
    ],
    "apache-spark": [
        _course(
            "Spark and Python for Big Data with PySpark",
            "Udemy",
            "https://www.udemy.com/course/spark-and-python-for-big-data-with-pyspark/",
            15,
            20,
            "intermediate",
        )
    ],
    "airflow": [
        _course(
            "Airflow Fundamentals",
            "Astronomer",
            "https://academy.astronomer.io/airflow-fundamentals",
            3,
            0,
            "beginner",
        )
    ],
    "dbt": [
        _course(
            "dbt Fundamentals",
            "dbt Labs",
            "https://learn.getdbt.com/courses/dbt-fundamentals",
            4,
            0,
            "beginner",
        )
    ],
    "databricks": [
        _course(
            "Databricks Lakehouse Fundamentals",
            "Databricks Academy",
            "https://www.databricks.com/learn/training/lakehouse-fundamentals",
            4,
            0,
            "beginner",
        )
    ],
    "snowflake": [
        _course(
            "Snowflake Fundamentals",
            "Snowflake",
            "https://learn.snowflake.com/en/courses/snowpro-core/",
            8,
            0,
            "beginner",
        )
    ],
    "java": [
        _course(
            "Java Programming and Software Engineering Fundamentals",
            "Duke University (Coursera)",
            "https://www.coursera.org/specializations/java-programming",
            60,
            0,
            "beginner",
        )
    ],
    "csharp": [
        _course(
            "C# Fundamentals",
            "Microsoft Learn",
            "https://learn.microsoft.com/en-us/dotnet/csharp/",
            12,
            0,
            "beginner",
        )
    ],
    "go": [
        _course(
            "A Tour of Go",
            "Google",
            "https://go.dev/tour/",
            6,
            0,
            "beginner",
        )
    ],
    "rust": [
        _course(
            "The Rust Programming Language",
            "Rust Foundation",
            "https://doc.rust-lang.org/book/",
            20,
            0,
            "beginner",
        )
    ],
    "kotlin": [
        _course(
            "Kotlin Basics",
            "JetBrains Academy",
            "https://hyperskill.org/tracks/18",
            10,
            0,
            "beginner",
        )
    ],
    "swift": [
        _course(
            "Develop in Swift Fundamentals",
            "Apple",
            "https://developer.apple.com/tutorials/develop-in-swift",
            15,
            0,
            "beginner",
        )
    ],
    "django": [
        _course(
            "Django for Everybody",
            "University of Michigan (Coursera)",
            "https://www.coursera.org/specializations/django",
            40,
            0,
            "intermediate",
        )
    ],
    "fastapi": [
        _course(
            "FastAPI Tutorial",
            "FastAPI (official docs)",
            "https://fastapi.tiangolo.com/tutorial/",
            8,
            0,
            "intermediate",
        )
    ],
    "flask": [
        _course(
            "Flask Web Development",
            "freeCodeCamp",
            "https://www.freecodecamp.org/news/how-to-build-a-web-application-with-flask/",
            6,
            0,
            "intermediate",
        )
    ],
    "graphql": [
        _course(
            "GraphQL Fundamentals",
            "Apollo GraphQL",
            "https://www.apollographql.com/tutorials/",
            6,
            0,
            "beginner",
        )
    ],
    "rest-api": [
        _course(
            "Postman API Fundamentals Student Expert",
            "Postman Academy",
            "https://academy.postman.com/",
            4,
            0,
            "beginner",
        )
    ],
    "prometheus": [
        _course(
            "Monitoring Systems and Services with Prometheus",
            "Linux Foundation",
            "https://training.linuxfoundation.org/training/monitoring-systems-and-services-with-prometheus-lfs241/",
            12,
            0,
            "intermediate",
        )
    ],
    "grafana": [
        _course(
            "Grafana Fundamentals",
            "Grafana Labs",
            "https://grafana.com/tutorials/grafana-fundamentals/",
            3,
            0,
            "beginner",
        )
    ],
    "system-design": [
        _course(
            "Grokking the System Design Interview",
            "DesignGurus",
            "https://www.designgurus.io/course/grokking-the-system-design-interview",
            20,
            79,
            "advanced",
        )
    ],
    "data-structures": [
        _course(
            "Data Structures and Algorithms",
            "freeCodeCamp",
            "https://www.freecodecamp.org/learn/coding-interview-prep/",
            10,
            0,
            "intermediate",
        )
    ],
    "algorithms": [
        _course(
            "Algorithms, Part I",
            "Princeton University (Coursera)",
            "https://www.coursera.org/learn/algorithms-part1",
            60,
            0,
            "advanced",
        )
    ],
    "agile": [
        _course(
            "Agile Fundamentals",
            "University of Virginia (Coursera)",
            "https://www.coursera.org/learn/agile-development",
            10,
            0,
            "beginner",
        )
    ],
    "scrum": [
        _course(
            "Scrum Master Certification",
            "LearnQuest (Coursera)",
            "https://www.coursera.org/specializations/scrum-master-certification",
            20,
            0,
            "beginner",
        )
    ],
}

CERTS: dict[str, list[dict[str, Any]]] = {
    "amazon-web-services": [
        _cert(
            "AWS Certified Solutions Architect - Associate",
            "Amazon Web Services",
            "https://aws.amazon.com/certification/certified-solutions-architect-associate/",
            36,
        ),
        _cert(
            "AWS Certified Cloud Practitioner",
            "Amazon Web Services",
            "https://aws.amazon.com/certification/certified-cloud-practitioner/",
            36,
        ),
    ],
    "azure": [
        _cert(
            "Microsoft Certified: Azure Fundamentals (AZ-900)",
            "Microsoft",
            "https://learn.microsoft.com/en-us/credentials/certifications/azure-fundamentals/",
            None,
        ),
        _cert(
            "Microsoft Certified: Azure Administrator Associate (AZ-104)",
            "Microsoft",
            "https://learn.microsoft.com/en-us/credentials/certifications/azure-administrator/",
            12,
        ),
        _cert(
            "Microsoft Certified: Azure AI Engineer Associate (AI-102)",
            "Microsoft",
            "https://learn.microsoft.com/en-us/credentials/certifications/azure-ai-engineer/",
            12,
        ),
    ],
    "google-cloud-platform": [
        _cert(
            "Google Cloud Associate Cloud Engineer",
            "Google Cloud",
            "https://cloud.google.com/learn/certification/cloud-engineer",
            24,
        )
    ],
    "kubernetes": [
        _cert(
            "Certified Kubernetes Administrator (CKA)",
            "Linux Foundation / CNCF",
            "https://training.linuxfoundation.org/certification/certified-kubernetes-administrator-cka/",
            36,
        ),
        _cert(
            "Certified Kubernetes Application Developer (CKAD)",
            "Linux Foundation / CNCF",
            "https://training.linuxfoundation.org/certification/certified-kubernetes-application-developer-ckad/",
            36,
        ),
    ],
    "terraform": [
        _cert(
            "HashiCorp Certified: Terraform Associate",
            "HashiCorp",
            "https://developer.hashicorp.com/certifications/infrastructure-automation",
            24,
        )
    ],
    "scrum": [
        _cert(
            "Professional Scrum Master I (PSM I)",
            "Scrum.org",
            "https://www.scrum.org/assessments/professional-scrum-master-i-certification",
            None,
        )
    ],
    "agile": [
        _cert(
            "PMI Agile Certified Practitioner (PMI-ACP)",
            "Project Management Institute",
            "https://www.pmi.org/certifications/agile-acp",
            36,
        )
    ],
    "application-security": [
        _cert(
            "CompTIA Security+",
            "CompTIA",
            "https://www.comptia.org/certifications/security",
            36,
        )
    ],
    "penetration-testing": [
        _cert(
            "OSCP - Offensive Security Certified Professional",
            "OffSec",
            "https://www.offsec.com/courses/pen-200/",
            None,
        ),
        _cert(
            "Certified Ethical Hacker (CEH)",
            "EC-Council",
            "https://www.eccouncil.org/train-certify/certified-ethical-hacker-ceh/",
            36,
        ),
    ],
    "network-security": [
        _cert(
            "Cisco Certified Network Associate (CCNA)",
            "Cisco",
            "https://www.cisco.com/site/us/en/learn/training-certifications/certifications/enterprise/ccna/index.html",
            36,
        )
    ],
    "computer-networks": [
        _cert(
            "Cisco Certified Network Associate (CCNA)",
            "Cisco",
            "https://www.cisco.com/site/us/en/learn/training-certifications/certifications/enterprise/ccna/index.html",
            36,
        )
    ],
    "java": [
        _cert(
            "Oracle Certified Professional: Java SE 17 Developer",
            "Oracle",
            "https://education.oracle.com/oracle-certified-professional-java-se-17-developer/trackp_OCPJAV17",
            None,
        )
    ],
    "mongodb": [
        _cert(
            "MongoDB Associate Developer",
            "MongoDB",
            "https://learn.mongodb.com/pages/mongodb-associate-developer-exam",
            36,
        )
    ],
    "snowflake": [
        _cert(
            "SnowPro Core Certification",
            "Snowflake",
            "https://www.snowflake.com/en/developers/certifications/",
            24,
        )
    ],
    "dbt": [
        _cert(
            "dbt Analytics Engineering Certification",
            "dbt Labs",
            "https://www.getdbt.com/certifications",
            24,
        )
    ],
    "machine-learning": [
        _cert(
            "AWS Certified Machine Learning - Specialty",
            "Amazon Web Services",
            "https://aws.amazon.com/certification/certified-machine-learning-specialty/",
            36,
        )
    ],
    "tensorflow": [
        _cert(
            "TensorFlow Developer Certificate",
            "Google",
            "https://www.tensorflow.org/certificate",
            36,
        )
    ],
    "data-warehouse": [
        _cert(
            "Databricks Certified Data Engineer Associate",
            "Databricks",
            "https://www.databricks.com/learn/certification/data-engineer-associate",
            24,
        )
    ],
    "unit-testing": [
        _cert(
            "ISTQB Certified Tester Foundation Level",
            "ISTQB",
            "https://www.istqb.org/certifications/certified-tester-foundation-level",
            None,
        )
    ],
    "python": [
        _cert(
            "PCEP - Certified Entry-Level Python Programmer",
            "Python Institute",
            "https://pythoninstitute.org/pcep",
            None,
        ),
        _cert(
            "PCAP - Certified Associate in Python Programming",
            "Python Institute",
            "https://pythoninstitute.org/pcap",
            None,
        ),
    ],
    "linux": [
        _cert(
            "LFCS - Linux Foundation Certified System Administrator",
            "Linux Foundation",
            "https://training.linuxfoundation.org/certification/linux-foundation-certified-sysadmin-lfcs/",
            36,
        )
    ],
    "git": [
        _cert(
            "GitHub Foundations",
            "GitHub",
            "https://resources.github.com/learn/certifications/",
            24,
        )
    ],
}


# --- T-030b: the coverage pass ---------------------------------------------------------------
# Added after the first seed: every skill the score weighs at >= 0.6 has a course, and the links
# that returned 404 on 2026-11-13 are replaced. Compact rows: (name, provider, url, hours,
# price_usd, level). No invented courses — each row is a real course or official learning resource
# with the hours the provider publishes. `_course` derives `free` from the price.

_COVERAGE_COURSES: dict[str, tuple[str, str, str, float, float, str]] = {
    "android": (
        "Android Basics with Compose",
        "Google",
        "https://developer.android.com/courses/android-basics-compose/course",
        60,
        0,
        "beginner",
    ),
    "angular": (
        "Angular tutorials",
        "Google",
        "https://angular.dev/tutorials/learn-angular",
        10,
        0,
        "beginner",
    ),
    "ansible": (
        "Ansible Essentials (DO007)",
        "Red Hat",
        "https://www.redhat.com/en/services/training/do007-ansible-essentials-simplicity-automation-technical-overview",
        8,
        0,
        "beginner",
    ),
    "api-design": (
        "API Design and Fundamentals of Apigee",
        "Google Cloud (Coursera)",
        "https://www.coursera.org/learn/api-design-apigee-gcp",
        8,
        0,
        "beginner",
    ),
    "application-security": (
        "Web Security Fundamentals",
        "KU Leuven (edX)",
        "https://www.edx.org/course/web-security-fundamentals",
        30,
        0,
        "beginner",
    ),
    "aspnet-core": (
        "Build web apps with ASP.NET Core",
        "Microsoft Learn",
        "https://learn.microsoft.com/en-us/training/paths/aspnet-core-web-app/",
        10,
        0,
        "beginner",
    ),
    "async-programming": (
        "Asynchronous JavaScript",
        "MDN Web Docs",
        "https://developer.mozilla.org/en-US/docs/Learn/JavaScript/Asynchronous",
        4,
        0,
        "beginner",
    ),
    "bash": (
        "The Unix Workbench",
        "Johns Hopkins University (Coursera)",
        "https://www.coursera.org/learn/unix",
        25,
        0,
        "beginner",
    ),
    "bigquery": (
        "BigQuery documentation",
        "Google Cloud",
        "https://cloud.google.com/bigquery/docs/introduction",
        5,
        0,
        "beginner",
    ),
    "c": (
        "C for Everyone: Programming Fundamentals",
        "UC Santa Cruz (Coursera)",
        "https://www.coursera.org/learn/c-for-everyone",
        25,
        0,
        "beginner",
    ),
    "caching": (
        "Redis for Developers",
        "Redis University",
        "https://university.redis.com/",
        6,
        0,
        "beginner",
    ),
    "ci-cd": (
        "Automate development tasks with GitHub Actions",
        "Microsoft Learn",
        "https://learn.microsoft.com/en-us/training/paths/github-actions/",
        8,
        0,
        "intermediate",
    ),
    "clean-code": (
        "Clean Code for Beginners",
        "freeCodeCamp",
        "https://www.freecodecamp.org/news/clean-coding-for-beginners/",
        3,
        0,
        "beginner",
    ),
    "cloud-security": (
        "Cloud Security Basics",
        "University of Minnesota (Coursera)",
        "https://www.coursera.org/learn/cloud-security-basics",
        12,
        0,
        "intermediate",
    ),
    "code-review": (
        "Google's Code Review Developer Guide",
        "Google",
        "https://google.github.io/eng-practices/review/",
        3,
        0,
        "intermediate",
    ),
    "computer-networks": (
        "The Bits and Bytes of Computer Networking",
        "Google (Coursera)",
        "https://www.coursera.org/learn/computer-networking",
        25,
        0,
        "beginner",
    ),
    "computer-vision": (
        "Computer Vision Basics",
        "University at Buffalo (Coursera)",
        "https://www.coursera.org/learn/computer-vision-basics",
        12,
        0,
        "beginner",
    ),
    "concurrency": (
        "Parallel Programming in Java",
        "Rice University (Coursera)",
        "https://www.coursera.org/learn/parallel-programming-in-java",
        20,
        0,
        "intermediate",
    ),
    "cpp": (
        "C++ For C Programmers",
        "UC Santa Cruz (Coursera)",
        "https://www.coursera.org/learn/c-plus-plus-a",
        25,
        0,
        "intermediate",
    ),
    "cryptography": (
        "Cryptography I",
        "Stanford University (Coursera)",
        "https://www.coursera.org/learn/crypto",
        25,
        0,
        "advanced",
    ),
    "css": (
        "HTML, CSS, and JavaScript for Web Developers",
        "Johns Hopkins University (Coursera)",
        "https://www.coursera.org/learn/html-css-javascript-for-web-developers",
        40,
        0,
        "beginner",
    ),
    "data-cleaning": (
        "Data Analysis with Python",
        "IBM (Coursera)",
        "https://www.coursera.org/learn/data-analysis-with-python",
        15,
        0,
        "beginner",
    ),
    "data-lake": (
        "Databricks Lakehouse Fundamentals",
        "Databricks Academy",
        "https://www.databricks.com/learn/training/lakehouse-fundamentals",
        4,
        0,
        "beginner",
    ),
    "data-modeling": (
        "Database Management Essentials",
        "University of Colorado (Coursera)",
        "https://www.coursera.org/learn/database-management",
        30,
        0,
        "intermediate",
    ),
    "data-pipeline": (
        "ETL and Data Pipelines with Shell, Airflow and Kafka",
        "IBM (Coursera)",
        "https://www.coursera.org/learn/etl-and-data-pipelines-shell-airflow-kafka",
        20,
        0,
        "intermediate",
    ),
    "data-quality": (
        "dbt Fundamentals",
        "dbt Labs",
        "https://learn.getdbt.com/courses/dbt-fundamentals",
        4,
        0,
        "beginner",
    ),
    "data-visualization": (
        "Data Visualization with Python",
        "IBM (Coursera)",
        "https://www.coursera.org/learn/python-for-data-visualization",
        15,
        0,
        "beginner",
    ),
    "data-warehouse": (
        "Data Warehouse Fundamentals",
        "IBM (Coursera)",
        "https://www.coursera.org/learn/data-warehouse-fundamentals",
        15,
        0,
        "intermediate",
    ),
    "database-design": (
        "Database Management Essentials",
        "University of Colorado (Coursera)",
        "https://www.coursera.org/learn/database-management",
        30,
        0,
        "intermediate",
    ),
    "design-patterns": (
        "Design Patterns",
        "University of Alberta (Coursera)",
        "https://www.coursera.org/learn/design-patterns",
        15,
        0,
        "intermediate",
    ),
    "distributed-systems": (
        "Cloud Computing Concepts, Part 1",
        "University of Illinois (Coursera)",
        "https://www.coursera.org/learn/cloud-computing",
        20,
        0,
        "advanced",
    ),
    "docker-compose": (
        "Docker Compose getting started",
        "Docker Inc.",
        "https://docs.docker.com/compose/gettingstarted/",
        3,
        0,
        "beginner",
    ),
    "dynamodb": (
        "Amazon DynamoDB Developer Guide",
        "Amazon Web Services",
        "https://docs.aws.amazon.com/amazondynamodb/latest/developerguide/GettingStartedDynamoDB.html",
        5,
        0,
        "beginner",
    ),
    "ec2": (
        "Amazon EC2 User Guide",
        "Amazon Web Services",
        "https://docs.aws.amazon.com/AWSEC2/latest/UserGuide/concepts.html",
        5,
        0,
        "beginner",
    ),
    "elasticsearch": (
        "Elasticsearch Engineer",
        "Elastic",
        "https://www.elastic.co/training/elasticsearch-engineer",
        20,
        0,
        "intermediate",
    ),
    "elt": (
        "ETL and Data Pipelines with Shell, Airflow and Kafka",
        "IBM (Coursera)",
        "https://www.coursera.org/learn/etl-and-data-pipelines-shell-airflow-kafka",
        20,
        0,
        "intermediate",
    ),
    "end-to-end-testing": (
        "Web and Mobile Testing with Selenium",
        "University of Minnesota (Coursera)",
        "https://www.coursera.org/learn/web-mobile-testing",
        20,
        0,
        "intermediate",
    ),
    "etl": (
        "ETL and Data Pipelines with Shell, Airflow and Kafka",
        "IBM (Coursera)",
        "https://www.coursera.org/learn/etl-and-data-pipelines-shell-airflow-kafka",
        20,
        0,
        "intermediate",
    ),
    "event-driven-architecture": (
        "Apache Kafka 101",
        "Confluent Developer",
        "https://developer.confluent.io/courses/apache-kafka/",
        5,
        0,
        "beginner",
    ),
    "express": (
        "Developing Backend Apps with Node.js and Express",
        "IBM (Coursera)",
        "https://www.coursera.org/learn/developing-backend-apps-with-nodejs-and-express",
        15,
        0,
        "intermediate",
    ),
    "feature-engineering": (
        "Machine Learning with Python",
        "IBM (Coursera)",
        "https://www.coursera.org/learn/machine-learning-with-python",
        25,
        0,
        "intermediate",
    ),
    "github": ("GitHub Skills", "GitHub", "https://skills.github.com/", 3, 0, "beginner"),
    "html": (
        "HTML, CSS, and JavaScript for Web Developers",
        "Johns Hopkins University (Coursera)",
        "https://www.coursera.org/learn/html-css-javascript-for-web-developers",
        40,
        0,
        "beginner",
    ),
    "http": (
        "The Bits and Bytes of Computer Networking",
        "Google (Coursera)",
        "https://www.coursera.org/learn/computer-networking",
        25,
        0,
        "beginner",
    ),
    "iam": (
        "AWS Identity and Access Management User Guide",
        "Amazon Web Services",
        "https://docs.aws.amazon.com/IAM/latest/UserGuide/introduction.html",
        4,
        0,
        "beginner",
    ),
    "indexing": (
        "Use The Index, Luke",
        "Markus Winand",
        "https://use-the-index-luke.com/",
        8,
        0,
        "intermediate",
    ),
    "integration-testing": (
        "Software Testing and Automation Specialization",
        "University of Minnesota (Coursera)",
        "https://www.coursera.org/specializations/software-testing-automation",
        40,
        0,
        "intermediate",
    ),
    "ios": (
        "Develop in Swift Fundamentals",
        "Apple",
        "https://developer.apple.com/tutorials/develop-in-swift",
        15,
        0,
        "beginner",
    ),
    "lambda": (
        "AWS Lambda Developer Guide",
        "Amazon Web Services",
        "https://docs.aws.amazon.com/lambda/latest/dg/welcome.html",
        4,
        0,
        "beginner",
    ),
    "matplotlib": (
        "Data Visualization with Python",
        "IBM (Coursera)",
        "https://www.coursera.org/learn/python-for-data-visualization",
        15,
        0,
        "beginner",
    ),
    "message-queues": (
        "Apache Kafka 101",
        "Confluent Developer",
        "https://developer.confluent.io/courses/apache-kafka/",
        5,
        0,
        "beginner",
    ),
    "microservices": (
        "Software Design and Architecture Specialization",
        "University of Alberta (Coursera)",
        "https://www.coursera.org/specializations/software-design-architecture",
        40,
        0,
        "intermediate",
    ),
    "mlops": (
        "Machine Learning Engineering for Production (MLOps)",
        "DeepLearning.AI (Coursera)",
        "https://www.coursera.org/specializations/machine-learning-engineering-for-production-mlops",
        60,
        0,
        "advanced",
    ),
    "multithreading": (
        "Parallel Programming in Java",
        "Rice University (Coursera)",
        "https://www.coursera.org/learn/parallel-programming-in-java",
        20,
        0,
        "intermediate",
    ),
    "nextjs": ("Learn Next.js", "Vercel", "https://nextjs.org/learn", 10, 0, "intermediate"),
    "nginx": (
        "NGINX Beginner's Guide",
        "NGINX",
        "https://nginx.org/en/docs/beginners_guide.html",
        3,
        0,
        "beginner",
    ),
    "oauth2": (
        "OAuth 2.0",
        "Auth0 Docs",
        "https://auth0.com/docs/authenticate/protocols/oauth",
        3,
        0,
        "intermediate",
    ),
    "observability": (
        "Grafana Fundamentals",
        "Grafana Labs",
        "https://grafana.com/tutorials/grafana-fundamentals/",
        3,
        0,
        "beginner",
    ),
    "operating-systems": (
        "Operating Systems and You: Becoming a Power User",
        "Google (Coursera)",
        "https://www.coursera.org/learn/os-power-user",
        25,
        0,
        "beginner",
    ),
    "owasp-top-10": (
        "OWASP Top 10",
        "TryHackMe",
        "https://tryhackme.com/room/owasptop10",
        3,
        0,
        "beginner",
    ),
    "php": (
        "Building Web Applications in PHP",
        "University of Michigan (Coursera)",
        "https://www.coursera.org/learn/web-applications-php",
        25,
        0,
        "beginner",
    ),
    "powershell": (
        "PowerShell 101",
        "Microsoft Learn",
        "https://learn.microsoft.com/en-us/powershell/scripting/learn/ps101/01-getting-started",
        6,
        0,
        "beginner",
    ),
    "prompt-engineering": (
        "ChatGPT Prompt Engineering for Developers",
        "DeepLearning.AI",
        "https://www.deeplearning.ai/short-courses/chatgpt-prompt-engineering-for-developers/",
        2,
        0,
        "beginner",
    ),
    "pyspark": (
        "Spark and Python for Big Data with PySpark",
        "Udemy",
        "https://www.udemy.com/course/spark-and-python-for-big-data-with-pyspark/",
        15,
        20,
        "intermediate",
    ),
    "pytest": (
        "pytest documentation",
        "pytest",
        "https://docs.pytest.org/en/stable/",
        5,
        0,
        "intermediate",
    ),
    "query-optimization": (
        "Use The Index, Luke",
        "Markus Winand",
        "https://use-the-index-luke.com/",
        8,
        0,
        "intermediate",
    ),
    "r": (
        "R Programming",
        "Johns Hopkins University (Coursera)",
        "https://www.coursera.org/learn/r-programming",
        25,
        0,
        "beginner",
    ),
    "rails": (
        "Full Stack Ruby on Rails",
        "The Odin Project",
        "https://www.theodinproject.com/paths/full-stack-ruby-on-rails",
        100,
        0,
        "intermediate",
    ),
    "redux": (
        "Redux Fundamentals",
        "Redux maintainers",
        "https://redux.js.org/tutorials/fundamentals/part-1-overview",
        4,
        0,
        "intermediate",
    ),
    "refactoring": (
        "Refactoring catalog",
        "Martin Fowler",
        "https://refactoring.com/catalog/",
        4,
        0,
        "advanced",
    ),
    "ruby": (
        "Full Stack Ruby on Rails",
        "The Odin Project",
        "https://www.theodinproject.com/paths/full-stack-ruby-on-rails",
        100,
        0,
        "beginner",
    ),
    "s3": (
        "Amazon S3 User Guide",
        "Amazon Web Services",
        "https://docs.aws.amazon.com/AmazonS3/latest/userguide/Welcome.html",
        4,
        0,
        "beginner",
    ),
    "scala": (
        "Functional Programming Principles in Scala",
        "EPFL (Coursera)",
        "https://www.coursera.org/learn/scala-functional-programming",
        25,
        0,
        "advanced",
    ),
    "secure-coding": (
        "OWASP Secure Coding Practices Quick Reference Guide",
        "OWASP",
        "https://owasp.org/www-project-secure-coding-practices-quick-reference-guide/",
        4,
        0,
        "intermediate",
    ),
    "serverless": (
        "Serverless Framework documentation",
        "Serverless Inc.",
        "https://www.serverless.com/framework/docs",
        5,
        0,
        "intermediate",
    ),
    "spring-boot": (
        "Spring Academy",
        "VMware",
        "https://spring.academy/courses",
        10,
        0,
        "intermediate",
    ),
    "sql-server": (
        "SQL Server documentation",
        "Microsoft Learn",
        "https://learn.microsoft.com/en-us/sql/sql-server/",
        8,
        0,
        "beginner",
    ),
    "sqlalchemy": (
        "SQLAlchemy Unified Tutorial",
        "SQLAlchemy",
        "https://docs.sqlalchemy.org/en/20/tutorial/",
        6,
        0,
        "intermediate",
    ),
    "tailwind-css": (
        "Tailwind CSS documentation",
        "Tailwind Labs",
        "https://tailwindcss.com/docs/installation",
        4,
        0,
        "beginner",
    ),
    "technical-documentation": (
        "Technical Writing",
        "Google",
        "https://developers.google.com/tech-writing",
        6,
        0,
        "beginner",
    ),
    "tensorflow": (
        "Introduction to TensorFlow for AI, ML and Deep Learning",
        "DeepLearning.AI (Coursera)",
        "https://www.coursera.org/learn/introduction-tensorflow",
        20,
        0,
        "beginner",
    ),
    "test-driven-development": (
        "Test-Driven Development with Python",
        "Obey the Testing Goat",
        "https://www.obeythetestinggoat.com/",
        20,
        0,
        "intermediate",
    ),
    "transactions": (
        "Database Management Essentials",
        "University of Colorado (Coursera)",
        "https://www.coursera.org/learn/database-management",
        30,
        0,
        "intermediate",
    ),
    "transformers": (
        "Natural Language Processing Course",
        "Hugging Face",
        "https://huggingface.co/learn/nlp-course",
        30,
        0,
        "intermediate",
    ),
    "typescript": (
        "Build JavaScript applications using TypeScript",
        "Microsoft Learn",
        "https://learn.microsoft.com/en-us/training/paths/build-javascript-applications-typescript/",
        10,
        0,
        "beginner",
    ),
    "unit-testing": (
        "Software Testing and Automation Specialization",
        "University of Minnesota (Coursera)",
        "https://www.coursera.org/specializations/software-testing-automation",
        40,
        0,
        "intermediate",
    ),
    "unix-shell": (
        "The Unix Workbench",
        "Johns Hopkins University (Coursera)",
        "https://www.coursera.org/learn/unix",
        25,
        0,
        "beginner",
    ),
    "version-control": (
        "Version Control with Git",
        "Atlassian",
        "https://www.atlassian.com/git/tutorials",
        4,
        0,
        "beginner",
    ),
    "vue": (
        "Vue.js Guide",
        "Vue.js",
        "https://vuejs.org/guide/introduction.html",
        8,
        0,
        "beginner",
    ),
    "web-accessibility": (
        "Web Accessibility",
        "Google (Udacity)",
        "https://www.udacity.com/course/web-accessibility--ud891",
        6,
        0,
        "beginner",
    ),
    # the dead links, replaced
    "agile": (
        "Agile with Atlassian Jira",
        "Atlassian (Coursera)",
        "https://www.coursera.org/learn/agile-atlassian-jira",
        10,
        0,
        "beginner",
    ),
    "airflow": (
        "Airflow tutorial",
        "Apache Airflow",
        "https://airflow.apache.org/docs/apache-airflow/stable/tutorial/index.html",
        6,
        0,
        "beginner",
    ),
    "flask": (
        "Flask tutorial",
        "Flask (official docs)",
        "https://flask.palletsprojects.com/en/stable/tutorial/",
        8,
        0,
        "intermediate",
    ),
    "kafka": (
        "Apache Kafka 101",
        "Confluent Developer",
        "https://developer.confluent.io/courses/apache-kafka/",
        5,
        0,
        "beginner",
    ),
    "mysql": (
        "MySQL Tutorial",
        "Oracle (MySQL documentation)",
        "https://dev.mysql.com/doc/refman/8.4/en/tutorial.html",
        10,
        0,
        "beginner",
    ),
    "natural-language-processing": (
        "Natural Language Processing Specialization",
        "DeepLearning.AI (Coursera)",
        "https://www.coursera.org/specializations/natural-language-processing",
        80,
        0,
        "intermediate",
    ),
    "numpy": ("NumPy learning resources", "NumPy", "https://numpy.org/learn/", 5, 0, "beginner"),
    "scrum": (
        "Professional Scrum Master training",
        "Scrum.org",
        "https://www.scrum.org/courses/professional-scrum-master-training",
        16,
        0,
        "beginner",
    ),
    "snowflake": (
        "Snowflake learning resources",
        "Snowflake",
        "https://learn.snowflake.com/",
        8,
        0,
        "beginner",
    ),
}

COURSES.update({skill: [_course(*entry)] for skill, entry in _COVERAGE_COURSES.items()})

# Certification coverage: only exam-based credentials with a stable issuer page. `validity_months`
# is None where the issuer states no expiry.
_COVERAGE_CERTS: dict[str, tuple[str, str, str, int | None]] = {
    "bash": (
        "LFCS - Linux Foundation Certified System Administrator",
        "Linux Foundation",
        "https://training.linuxfoundation.org/certification/linux-foundation-certified-sysadmin-lfcs/",
        36,
    ),
    "ci-cd": ("GitHub Actions", "GitHub", "https://resources.github.com/learn/certifications/", 24),
    "cpp": (
        "C++ Certified Associate Programmer (CPA)",
        "C++ Institute",
        "https://cppinstitute.org/",
        None,
    ),
    "css": (
        "W3C Front-End Web Developer Professional Certificate",
        "W3C (edX)",
        "https://www.edx.org/professional-certificate/w3cx-front-end-web-developer",
        None,
    ),
    "html": (
        "W3C Front-End Web Developer Professional Certificate",
        "W3C (edX)",
        "https://www.edx.org/professional-certificate/w3cx-front-end-web-developer",
        None,
    ),
    "integration-testing": (
        "ISTQB Certified Tester Foundation Level",
        "ISTQB",
        "https://www.istqb.org/certifications/certified-tester-foundation-level",
        None,
    ),
    "postgresql": (
        "PostgreSQL Associate Certification",
        "EDB",
        "https://www.enterprisedb.com/training",
        None,
    ),
    "redis": (
        "Redis Certified Developer",
        "Redis",
        "https://university.redis.com/certification/",
        None,
    ),
    "dbt": (
        "dbt Analytics Engineering Certification",
        "dbt Labs",
        "https://learn.getdbt.com/",
        24,
    ),
}

CERTS.update({skill: [_cert(*entry)] for skill, entry in _COVERAGE_CERTS.items()})


# --- T-030c: the common skills the sweep found missing ----------------------------------------
# The manager swept ~280 realistic CV words (2026-11-13): Node.js — used by every JavaScript
# developer — had no row at all. These are the real, named-in-CVs skills from that sweep; the ones
# deliberately left out (Trello, Slack, Postman, Monorepo, …) are pinned with a reason in the
# coverage test. Compact rows: (name, provider, url, hours, price_usd, level).

_EXTRA_SKILLS: dict[str, list[dict[str, Any]]] = {
    "languages": [
        _skill("objective-c", "Objective-C", ("objective c", "objc", "obj-c"), 0.6),
        _skill("erlang", "Erlang", ("erlang otp", "erlang lang"), 0.45),
        _skill("clojure", "Clojure", ("clojure lang", "clj"), 0.45),
        _skill(
            "solidity",
            "Solidity",
            ("solidity lang", "solidity smart contracts"),
            0.5,
        ),
    ],
    "frontend": [
        _skill(
            "web-components",
            "Web Components",
            ("web components", "custom elements"),
            0.55,
            ("javascript",),
        ),
        _skill("lit", "Lit", ("lit-html", "lit element", "lit js"), 0.45, ("javascript",)),
        _skill("puppeteer", "Puppeteer", ("puppeteer js", "headless chrome"), 0.5, ("javascript",)),
    ],
    "backend": [
        _skill(
            "nodejs",
            "Node.js",
            ("node", "node.js", "node js", "node 18", "node 20", "nodejs 20"),
            0.85,
            ("javascript",),
        ),
        _skill(
            "dotnet",
            ".NET",
            (".net", "dotnet core", ".net core", ".net 8", "dotnet 8"),
            0.8,
            ("csharp",),
        ),
        _skill("symfony", "Symfony", ("symfony php", "symfony framework"), 0.5, ("php",)),
        _skill("trpc", "tRPC", ("trpc.io", "typescript rpc"), 0.45, ("typescript",)),
        _skill(
            "socket-io",
            "Socket.IO",
            ("socket.io", "socket io"),
            0.55,
            ("javascript",),
        ),
        _skill("rabbitmq", "RabbitMQ", ("rabbit mq", "rabbitmq server"), 0.7),
        _skill("nats", "NATS", ("nats.io", "nats streaming"), 0.45),
        _skill("celery", "Celery", ("celery python", "celery workers"), 0.6, ("python",)),
        _skill("sidekiq", "Sidekiq", ("sidekiq ruby", "sidekiq jobs"), 0.5, ("ruby",)),
        _skill(
            "spring-security",
            "Spring Security",
            ("spring security", "spring sec"),
            0.6,
            ("spring-boot",),
        ),
        _skill("hibernate", "Hibernate", ("hibernate orm", "jpa hibernate"), 0.6, ("java",)),
        _skill(
            "drizzle", "Drizzle ORM", ("drizzle orm", "drizzle typescript"), 0.45, ("typescript",)
        ),
        _skill("pydantic", "Pydantic", ("pydantic v2", "pydantic models"), 0.65, ("python",)),
        _skill(
            "alembic",
            "Alembic",
            ("alembic migrations", "alembic python"),
            0.6,
            ("sqlalchemy",),
        ),
        _skill(
            "openapi",
            "OpenAPI",
            ("open api", "openapi 3", "openapi spec"),
            0.65,
            ("rest-api",),
        ),
    ],
    "databases": [
        _skill("vertica", "Vertica", ("vertica db", "vertica analytics"), 0.4, ("sql",)),
        _skill("influxdb", "InfluxDB", ("influx db", "influxdb 2"), 0.5),
        _skill(
            "timescaledb",
            "TimescaleDB",
            ("timescale db", "timescale"),
            0.45,
            ("postgresql",),
        ),
    ],
    "data-engineering": [
        _skill("airbyte", "Airbyte", ("airbyte cloud", "airbyte connectors"), 0.55),
        _skill("fivetran", "Fivetran", ("fivetran connectors", "fivetran elt"), 0.5),
        _skill("debezium", "Debezium", ("debezium cdc", "debezium kafka"), 0.45, ("kafka",)),
        _skill(
            "kafka-connect",
            "Kafka Connect",
            ("kafka connect", "kafka connectors"),
            0.5,
            ("kafka",),
        ),
        _skill("pig", "Apache Pig", ("apache pig", "pig latin"), 0.3, ("hadoop",)),
    ],
    "analytics": [
        _skill(
            "amplitude",
            "Amplitude",
            ("amplitude analytics", "amplitude product analytics"),
            0.45,
        ),
        _skill("mixpanel", "Mixpanel", ("mixpanel analytics", "mixpanel events"), 0.45),
        _skill("polars", "Polars", ("polars dataframe", "polars python"), 0.5, ("python",)),
    ],
    "machine-learning": [
        _skill(
            "spacy", "spaCy", ("spacy nlp", "spacy python"), 0.5, ("natural-language-processing",)
        ),
        _skill(
            "nltk",
            "NLTK",
            ("natural language toolkit", "nltk python"),
            0.45,
            ("natural-language-processing",),
        ),
        _skill(
            "weights-and-biases",
            "Weights & Biases",
            ("wandb", "weights & biases", "weights and biases"),
            0.5,
            ("machine-learning",),
        ),
    ],
    "cloud": [
        _skill(
            "ecs",
            "Amazon ECS",
            ("amazon ecs", "aws ecs", "elastic container service"),
            0.6,
            ("amazon-web-services",),
        ),
        _skill("fargate", "AWS Fargate", ("aws fargate", "amazon fargate"), 0.55, ("ecs",)),
        _skill(
            "rds",
            "Amazon RDS",
            ("amazon rds", "aws rds", "relational database service"),
            0.6,
            ("amazon-web-services",),
        ),
        _skill(
            "cloudfront",
            "Amazon CloudFront",
            ("amazon cloudfront", "aws cloudfront"),
            0.55,
            ("amazon-web-services",),
        ),
        _skill(
            "route-53",
            "Amazon Route 53",
            ("route53", "route 53", "aws route 53"),
            0.5,
            ("amazon-web-services",),
        ),
        _skill(
            "bigtable",
            "Cloud Bigtable",
            ("google bigtable", "cloud bigtable"),
            0.45,
            ("google-cloud-platform",),
        ),
        _skill("cloudflare", "Cloudflare", ("cloudflare workers", "cloudflare cdn"), 0.6),
        _skill("heroku", "Heroku", ("heroku dynos", "heroku platform"), 0.55),
        _skill("vercel", "Vercel", ("vercel platform", "vercel deployments"), 0.6),
        _skill("netlify", "Netlify", ("netlify platform", "netlify deployments"), 0.5),
        _skill("digitalocean", "DigitalOcean", ("digital ocean", "digitalocean droplets"), 0.5),
        _skill("linode", "Linode", ("linode cloud", "akamai linode"), 0.35),
    ],
    "devops": [
        _skill("flux", "Flux", ("fluxcd", "flux cd", "gitops flux"), 0.45, ("kubernetes",)),
        _skill("pulumi", "Pulumi", ("pulumi iac", "pulumi cloud"), 0.5),
        _skill("teamcity", "TeamCity", ("team city", "jetbrains teamcity"), 0.4),
        _skill("new-relic", "New Relic", ("newrelic", "new relic monitoring"), 0.55),
        _skill("jaeger", "Jaeger", ("jaeger tracing", "jaeger ui"), 0.45, ("opentelemetry",)),
        _skill("sentry", "Sentry", ("sentry io", "sentry monitoring"), 0.55),
        _skill("pagerduty", "PagerDuty", ("pager duty", "pagerduty alerts"), 0.5),
    ],
    "security": [
        _skill("sonarqube", "SonarQube", ("sonar qube", "sonarcloud", "sonar"), 0.55),
        _skill("snyk", "Snyk", ("snyk security", "snyk io"), 0.5, ("application-security",)),
        _skill("trivy", "Trivy", ("trivy scanner", "aqua trivy"), 0.45, ("application-security",)),
    ],
    "practices": [
        _skill(
            "jira", "Jira", ("atlassian jira", "jira software", "jira tickets"), 0.6, ("agile",)
        ),
        _skill(
            "bitbucket", "Bitbucket", ("bitbucket cloud", "bitbucket pipelines"), 0.45, ("git",)
        ),
    ],
    "mobile": [
        _skill("expo", "Expo", ("expo cli", "expo sdk"), 0.5, ("react-native",)),
    ],
}

for _category, _skills in _EXTRA_SKILLS.items():
    CATEGORIES.setdefault(_category, []).extend(_skills)

_EXTRA_COURSES: dict[str, tuple[str, str, str, float, float, str]] = {
    "nodejs": (
        "Node.js learning resources",
        "Node.js",
        "https://nodejs.org/en/learn",
        10,
        0,
        "beginner",
    ),
    "dotnet": (
        "Introduction to .NET",
        "Microsoft Learn",
        "https://learn.microsoft.com/en-us/dotnet/core/introduction",
        5,
        0,
        "beginner",
    ),
    "objective-c": (
        "Objective-C documentation",
        "Apple",
        "https://developer.apple.com/documentation/objectivec",
        5,
        0,
        "intermediate",
    ),
    "erlang": (
        "Erlang/OTP getting started",
        "Erlang/OTP",
        "https://www.erlang.org/doc/getting_started/intro.html",
        6,
        0,
        "beginner",
    ),
    "clojure": (
        "Clojure for the Brave and True",
        "Daniel Higginbotham",
        "https://www.braveclojure.com/clojure-for-the-brave-and-true/",
        20,
        0,
        "beginner",
    ),
    "solidity": (
        "Solidity by Example",
        "Solidity by Example",
        "https://solidity-by-example.org/",
        8,
        0,
        "intermediate",
    ),
    "web-components": (
        "Web Components",
        "MDN Web Docs",
        "https://developer.mozilla.org/en-US/docs/Web/API/Web_components",
        4,
        0,
        "intermediate",
    ),
    "lit": ("Lit documentation", "Lit", "https://lit.dev/docs/", 5, 0, "intermediate"),
    "puppeteer": ("Puppeteer guides", "Puppeteer", "https://pptr.dev/guides", 4, 0, "intermediate"),
    "symfony": (
        "Symfony documentation",
        "Symfony",
        "https://symfony.com/doc/current/index.html",
        8,
        0,
        "intermediate",
    ),
    "trpc": ("tRPC documentation", "tRPC", "https://trpc.io/docs/", 4, 0, "intermediate"),
    "socket-io": (
        "Socket.IO tutorial",
        "Socket.IO",
        "https://socket.io/docs/v4/tutorial/introduction",
        4,
        0,
        "beginner",
    ),
    "rabbitmq": (
        "RabbitMQ tutorials",
        "RabbitMQ",
        "https://www.rabbitmq.com/tutorials",
        5,
        0,
        "beginner",
    ),
    "nats": ("NATS documentation", "NATS", "https://docs.nats.io/", 5, 0, "intermediate"),
    "celery": (
        "First steps with Celery",
        "Celery",
        "https://docs.celeryq.dev/en/stable/getting-started/first-steps-with-celery.html",
        5,
        0,
        "intermediate",
    ),
    "sidekiq": (
        "Sidekiq getting started",
        "Sidekiq",
        "https://github.com/sidekiq/sidekiq/wiki/Getting-Started",
        4,
        0,
        "intermediate",
    ),
    "spring-security": (
        "Spring Security reference",
        "Spring",
        "https://docs.spring.io/spring-security/reference/index.html",
        8,
        0,
        "advanced",
    ),
    "hibernate": (
        "Hibernate ORM documentation",
        "Hibernate",
        "https://hibernate.org/orm/documentation/",
        8,
        0,
        "intermediate",
    ),
    "drizzle": (
        "Drizzle ORM documentation",
        "Drizzle",
        "https://orm.drizzle.team/docs/overview",
        5,
        0,
        "intermediate",
    ),
    "pydantic": (
        "Pydantic documentation",
        "Pydantic",
        "https://docs.pydantic.dev/latest/",
        5,
        0,
        "intermediate",
    ),
    "alembic": (
        "Alembic tutorial",
        "Alembic",
        "https://alembic.sqlalchemy.org/en/latest/tutorial.html",
        4,
        0,
        "intermediate",
    ),
    "openapi": (
        "OpenAPI Specification",
        "OpenAPI Initiative",
        "https://spec.openapis.org/oas/latest.html",
        4,
        0,
        "intermediate",
    ),
    "vertica": (
        "Vertica documentation",
        "OpenText Vertica",
        "https://docs.vertica.com/",
        6,
        0,
        "intermediate",
    ),
    "influxdb": (
        "InfluxDB documentation",
        "InfluxData",
        "https://docs.influxdata.com/influxdb/",
        6,
        0,
        "intermediate",
    ),
    "timescaledb": (
        "TimescaleDB documentation",
        "Timescale",
        "https://docs.timescale.com/",
        5,
        0,
        "intermediate",
    ),
    "airbyte": ("Airbyte documentation", "Airbyte", "https://docs.airbyte.com/", 5, 0, "beginner"),
    "fivetran": (
        "Fivetran documentation",
        "Fivetran",
        "https://fivetran.com/docs",
        4,
        0,
        "beginner",
    ),
    "debezium": (
        "Debezium documentation",
        "Debezium",
        "https://debezium.io/documentation/",
        5,
        0,
        "intermediate",
    ),
    "kafka-connect": (
        "Kafka Connect",
        "Apache Kafka",
        "https://kafka.apache.org/documentation/#connect",
        5,
        0,
        "intermediate",
    ),
    "pig": ("Apache Pig", "Apache Pig", "https://pig.apache.org/", 3, 0, "advanced"),
    "amplitude": (
        "Amplitude Academy",
        "Amplitude",
        "https://academy.amplitude.com/",
        4,
        0,
        "beginner",
    ),
    "mixpanel": (
        "Mixpanel documentation",
        "Mixpanel",
        "https://docs.mixpanel.com/",
        4,
        0,
        "beginner",
    ),
    "polars": ("Polars documentation", "Polars", "https://docs.pola.rs/", 5, 0, "intermediate"),
    "spacy": ("spaCy course", "Explosion", "https://course.spacy.io/", 8, 0, "intermediate"),
    "nltk": (
        "Natural Language Processing with Python",
        "NLTK",
        "https://www.nltk.org/book/",
        15,
        0,
        "intermediate",
    ),
    "weights-and-biases": (
        "Weights & Biases documentation",
        "Weights & Biases",
        "https://docs.wandb.ai/",
        5,
        0,
        "beginner",
    ),
    "ecs": (
        "Amazon ECS Developer Guide",
        "Amazon Web Services",
        "https://docs.aws.amazon.com/AmazonECS/latest/developerguide/Welcome.html",
        5,
        0,
        "intermediate",
    ),
    "fargate": (
        "AWS Fargate",
        "Amazon Web Services",
        "https://docs.aws.amazon.com/AmazonECS/latest/userguide/what-is-fargate.html",
        3,
        0,
        "intermediate",
    ),
    "rds": (
        "Amazon RDS User Guide",
        "Amazon Web Services",
        "https://docs.aws.amazon.com/AmazonRDS/latest/UserGuide/Welcome.html",
        5,
        0,
        "beginner",
    ),
    "cloudfront": (
        "Amazon CloudFront Developer Guide",
        "Amazon Web Services",
        "https://docs.aws.amazon.com/AmazonCloudFront/latest/DeveloperGuide/Introduction.html",
        4,
        0,
        "intermediate",
    ),
    "route-53": (
        "Amazon Route 53 Developer Guide",
        "Amazon Web Services",
        "https://docs.aws.amazon.com/Route53/latest/DeveloperGuide/Welcome.html",
        4,
        0,
        "beginner",
    ),
    "bigtable": (
        "Bigtable documentation",
        "Google Cloud",
        "https://cloud.google.com/bigtable/docs",
        5,
        0,
        "intermediate",
    ),
    "cloudflare": (
        "Cloudflare Learning Center",
        "Cloudflare",
        "https://www.cloudflare.com/learning/",
        5,
        0,
        "beginner",
    ),
    "heroku": ("Heroku Dev Center", "Heroku", "https://devcenter.heroku.com/", 5, 0, "beginner"),
    "vercel": ("Vercel documentation", "Vercel", "https://vercel.com/docs", 4, 0, "intermediate"),
    "netlify": ("Netlify documentation", "Netlify", "https://docs.netlify.com/", 4, 0, "beginner"),
    "digitalocean": (
        "DigitalOcean tutorials",
        "DigitalOcean",
        "https://docs.digitalocean.com/tutorials/",
        5,
        0,
        "beginner",
    ),
    "linode": (
        "Akamai Linode documentation",
        "Akamai",
        "https://techdocs.akamai.com/linode/",
        4,
        0,
        "beginner",
    ),
    "flux": ("Flux documentation", "Flux", "https://fluxcd.io/flux/", 5, 0, "intermediate"),
    "pulumi": ("Pulumi Learn", "Pulumi", "https://www.pulumi.com/learn/", 6, 0, "intermediate"),
    "teamcity": (
        "TeamCity documentation",
        "JetBrains",
        "https://www.jetbrains.com/help/teamcity/teamcity-documentation.html",
        5,
        0,
        "intermediate",
    ),
    "new-relic": (
        "New Relic documentation",
        "New Relic",
        "https://docs.newrelic.com/",
        5,
        0,
        "beginner",
    ),
    "jaeger": (
        "Jaeger documentation",
        "Jaeger",
        "https://www.jaegertracing.io/docs/",
        4,
        0,
        "intermediate",
    ),
    "sentry": ("Sentry documentation", "Sentry", "https://docs.sentry.io/", 4, 0, "beginner"),
    "pagerduty": (
        "PagerDuty documentation",
        "PagerDuty",
        "https://support.pagerduty.com/",
        3,
        0,
        "beginner",
    ),
    "sonarqube": (
        "SonarQube documentation",
        "SonarSource",
        "https://docs.sonarsource.com/sonarqube/",
        4,
        0,
        "intermediate",
    ),
    "snyk": ("Snyk Learn", "Snyk", "https://learn.snyk.io/", 4, 0, "beginner"),
    "trivy": (
        "Trivy documentation",
        "Trivy",
        "https://trivy.dev/latest/docs/",
        4,
        0,
        "intermediate",
    ),
    "jira": (
        "Jira guides",
        "Atlassian",
        "https://www.atlassian.com/software/jira/guides",
        3,
        0,
        "beginner",
    ),
    "bitbucket": (
        "Bitbucket Cloud documentation",
        "Atlassian",
        "https://support.atlassian.com/bitbucket-cloud/",
        4,
        0,
        "beginner",
    ),
    "expo": ("Expo documentation", "Expo", "https://docs.expo.dev/", 5, 0, "beginner"),
}

COURSES.update({skill: [_course(*entry)] for skill, entry in _EXTRA_COURSES.items()})

_EXTRA_CERTS: dict[str, tuple[str, str, str, int | None]] = {
    "nodejs": (
        "OpenJS Node.js Application Developer (JSNAD)",
        "OpenJS Foundation",
        "https://openjsf.org/certification/",
        36,
    ),
}

CERTS.update({skill: [_cert(*entry)] for skill, entry in _EXTRA_CERTS.items()})
