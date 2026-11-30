"""
Portfolio Project Recommendations Service (#SkillGapPortfolio).
================================================================
Suggests targeted portfolio project ideas that close a student's identified skill gaps.

Key Capabilities:
1. For each major missing skill, suggests 2 to 3 practical, interview-worthy portfolio project ideas.
2. Each project idea provides:
   - One-line goal explaining what the project achieves
   - Suggested tech stack combining the missing skill with skills the student ALREADY possesses
   - Concrete feature checklist (3-5 functional milestones)
   - Calibrated difficulty level (Beginner, Intermediate, Advanced)
   - ATS-ready resume bullet point template with clear placeholders (e.g. [Action Verb], [metric])
3. Builds on skills the student already has so projects feel achievable and rewarding.
"""

from __future__ import annotations

import logging
import re
from typing import Any, Dict, List, Optional, Set, Tuple

logger = logging.getLogger(__name__)

# Common baseline skills for fallback tech stack synthesis if student has few detected skills
DEFAULT_FOUNDATIONAL_SKILLS = ["Git", "REST APIs", "Python", "SQL"]

# Curated catalog of high-impact portfolio projects for common missing skills
# Each entry contains 2-3 structured project ideas
CURATED_PORTFOLIO_PROJECTS_CATALOG: Dict[str, List[Dict[str, Any]]] = {
    "docker": [
        {
            "title": "Containerized Full-Stack Web Service with Docker Compose",
            "goal": "Containerize an application backend, database, and cache into isolated microservices with one-command orchestration.",
            "difficulty": "Beginner",
            "primary_missing_skill": "Docker",
            "default_complementary_tech": ["PostgreSQL", "Redis", "Nginx"],
            "feature_checklist": [
                "Write optimized multi-stage Dockerfile minimizing container image footprint",
                "Orchestrate application, PostgreSQL database, and Redis cache via Docker Compose",
                "Configure persistent volume mounts for database data preservation across restarts",
                "Implement healthcheck endpoints and automatic container restart policies",
                "Document local developer environment setup and one-command launch in README"
            ],
            "resume_bullet_template": "Containerized a full-stack [application/microservice] using Docker and Docker Compose, reducing local development setup time by [X]% and orchestrating [N] isolated service containers with automated health checks.",
            "estimated_duration": "1-2 weeks"
        },
        {
            "title": "Microservices Distributed Task Processing Pipeline",
            "goal": "Build an asynchronous distributed worker pipeline processing heavy background jobs in isolated Docker containers.",
            "difficulty": "Intermediate",
            "primary_missing_skill": "Docker",
            "default_complementary_tech": ["Redis / RabbitMQ", "Docker Compose", "REST APIs"],
            "feature_checklist": [
                "Implement decoupled producer-consumer task queue architecture for async workloads",
                "Containerize background task workers with CPU and memory resource constraints",
                "Set up bridge networking and internal DNS service discovery between microservices",
                "Configure automated image build and vulnerability scanning via GitHub Actions CI",
                "Add graceful container termination handling in-flight background job completion"
            ],
            "resume_bullet_template": "Architected and deployed a containerized background processing system using Docker and [message queue, e.g. Redis/RabbitMQ], processing [X,000+] asynchronous tasks daily with [Y]% improved throughput.",
            "estimated_duration": "2 weeks"
        },
        {
            "title": "Zero-Downtime Blue/Green Container Deployment Setup",
            "goal": "Deploy a containerized production environment with an Nginx reverse proxy enabling zero-downtime rolling updates.",
            "difficulty": "Advanced",
            "primary_missing_skill": "Docker",
            "default_complementary_tech": ["Nginx", "Bash", "GitHub Actions"],
            "feature_checklist": [
                "Configure Nginx reverse proxy with dynamic upstream traffic routing and SSL termination",
                "Automate Blue/Green container provisioning and teardown via automated deployment scripts",
                "Implement automated rollback mechanism triggered by failed healthcheck probes",
                "Benchmark and verify zero dropped client connections during live container swaps",
                "Implement structured Docker logging aggregation with automated log rotation"
            ],
            "resume_bullet_template": "Engineered a zero-downtime Blue/Green container deployment architecture using Docker and Nginx, achieving [99.99%] service uptime and seamless rollouts across [N] production versions.",
            "estimated_duration": "2-3 weeks"
        }
    ],

    "kubernetes": [
        {
            "title": "Resilient Microservice Cluster on Local Kubernetes (k3s / Minikube)",
            "goal": "Deploy and manage a resilient multi-tier web application on Kubernetes with automated healing and discovery.",
            "difficulty": "Beginner",
            "primary_missing_skill": "Kubernetes",
            "default_complementary_tech": ["Docker", "kubectl", "Nginx Ingress"],
            "feature_checklist": [
                "Author declarative YAML manifests for Deployments, Pods, and ClusterIP Services",
                "Configure Ingress controller routing external HTTP traffic to internal microservices",
                "Externalize configuration and credentials using ConfigMaps and Kubernetes Secrets",
                "Demonstrate self-healing capabilities by simulating pod crashes and automatic restart",
                "Define liveness and readiness probes ensuring traffic only routes to healthy pods"
            ],
            "resume_bullet_template": "Deployed a resilient multi-tier microservice architecture to Kubernetes, configuring declarative Deployments, Ingress routing, and ConfigMaps to maintain [99.9%] service availability.",
            "estimated_duration": "1-2 weeks"
        },
        {
            "title": "Horizontal Autoscaling Microservice with Custom Prometheus Metrics",
            "goal": "Implement automated horizontal pod autoscaling responding dynamically to synthetic traffic spikes.",
            "difficulty": "Intermediate",
            "primary_missing_skill": "Kubernetes",
            "default_complementary_tech": ["Prometheus", "HPA", "Docker"],
            "feature_checklist": [
                "Configure Horizontal Pod Autoscaler (HPA) targeting CPU utilization and custom metrics",
                "Simulate traffic surges with Locust/k6 and record dynamic pod scale-out and scale-in",
                "Set resource requests and limits preventing noisy-neighbor resource starvation",
                "Implement rolling deployment strategies with maxSurge and maxUnavailable guarantees",
                "Set up PersistentVolumeClaims (PVC) and StorageClasses for stateful data persistence"
            ],
            "resume_bullet_template": "Implemented automated Horizontal Pod Autoscaling (HPA) on Kubernetes, enabling dynamic scale-out from [N] to [M] replicas under load spikes of [X,000 RPS] with zero request timeouts.",
            "estimated_duration": "2 weeks"
        },
        {
            "title": "GitOps Continuous Delivery Pipeline with ArgoCD & Helm",
            "goal": "Automate declarative cluster state synchronization directly from Git commits using Helm and GitOps.",
            "difficulty": "Advanced",
            "primary_missing_skill": "Kubernetes",
            "default_complementary_tech": ["Helm", "ArgoCD", "Git", "GitHub Actions"],
            "feature_checklist": [
                "Package multi-environment application manifests into parameterized Helm charts",
                "Set up ArgoCD controller tracking Git repository branches for automatic sync",
                "Implement automated rollback and drift detection when cluster state diverges from Git",
                "Configure role-based access control (RBAC) and network security policies across namespaces",
                "Document end-to-end GitOps deployment workflow from pull request to live cluster"
            ],
            "resume_bullet_template": "Built a GitOps continuous delivery pipeline with Kubernetes, Helm, and ArgoCD, automating deployments across [staging/production] environments and cutting release cycle time by [X]%.",
            "estimated_duration": "3 weeks"
        }
    ],

    "redis": [
        {
            "title": "High-Throughput In-Memory Caching & Session Store",
            "goal": "Implement an intelligent cache-aside layer accelerating high-latency database queries and user sessions.",
            "difficulty": "Beginner",
            "primary_missing_skill": "Redis",
            "default_complementary_tech": ["PostgreSQL / MySQL", "REST APIs"],
            "feature_checklist": [
                "Implement Cache-Aside (Lazy Loading) pattern with configurable TTL expiration policies",
                "Add write-through cache invalidation on database updates to prevent stale reads",
                "Store user authentication sessions in Redis with sliding window expiration",
                "Measure and visualize database query latency reduction before and after Redis caching",
                "Implement fallback logic ensuring graceful query degradation if Redis is unreachable"
            ],
            "resume_bullet_template": "Implemented a Redis in-memory caching layer with TTL-based cache-aside policies, reducing database query latency from [X ms] to [Y ms] and cutting database load by [Z]%.",
            "estimated_duration": "1-2 weeks"
        },
        {
            "title": "Distributed API Rate Limiter with Sliding Window & Lua Scripts",
            "goal": "Build a production-grade distributed API rate limiting middleware preventing denial of service and API abuse.",
            "difficulty": "Intermediate",
            "primary_missing_skill": "Redis",
            "default_complementary_tech": ["REST APIs", "Lua", "Docker"],
            "feature_checklist": [
                "Implement sliding window counter rate limiting algorithm using Redis sorted sets (ZSET)",
                "Execute atomic rate limit checks via custom Redis Lua scripts to eliminate race conditions",
                "Return standard HTTP 429 headers (Retry-After, X-RateLimit-Remaining, X-RateLimit-Limit)",
                "Support tiered rate limits based on API client authentication key tiers",
                "Write automated integration tests validating rate threshold enforcement and recovery"
            ],
            "resume_bullet_template": "Engineered an atomic distributed rate limiter using Redis and Lua scripting, protecting [N] public API endpoints against bursts of [X,000+] requests/min with sub-[Y ms] latency overhead.",
            "estimated_duration": "2 weeks"
        },
        {
            "title": "Real-Time Event Broadcast & Leaderboard Engine",
            "goal": "Construct a real-time gamification leaderboard and live event notification engine using Redis data structures.",
            "difficulty": "Advanced",
            "primary_missing_skill": "Redis",
            "default_complementary_tech": ["WebSockets", "Pub/Sub", "REST APIs"],
            "feature_checklist": [
                "Build dynamic high-concurrency leaderboard using Redis Sorted Sets (ZADD, ZREVRANGE, ZRANK)",
                "Implement live event notification broadcasting via Redis Pub/Sub channels to WebSockets",
                "Support real-time percentile ranking calculations across 100,000+ active user scores",
                "Implement Redis Streams for durable event logging and consumer group offset management",
                "Benchmark concurrent write throughput under 10,000 simultaneous simulated players"
            ],
            "resume_bullet_template": "Developed a real-time leaderboard and notifications system using Redis Sorted Sets and Pub/Sub, delivering live rank updates to [X,000+] concurrent users with [sub-10ms] response times.",
            "estimated_duration": "2-3 weeks"
        }
    ],

    "postgresql": [
        {
            "title": "Normalized Relational Database Schema & Query Optimization Sandbox",
            "goal": "Design a 3NF normalized schema with optimized indexes, window functions, and EXPLAIN query plan benchmarking.",
            "difficulty": "Beginner",
            "primary_missing_skill": "PostgreSQL",
            "default_complementary_tech": ["SQL", "Python / Node", "Docker"],
            "feature_checklist": [
                "Design normalized relational schema (Third Normal Form) with foreign key constraints",
                "Author complex analytical queries utilizing Window Functions (RANK, ROW_NUMBER) and CTEs",
                "Analyze query execution plans using EXPLAIN ANALYZE to identify sequential scan bottlenecks",
                "Implement B-Tree, partial, and multi-column composite indexes to optimize slow joins",
                "Write database migration scripts for reproducible schema versioning"
            ],
            "resume_bullet_template": "Designed a normalized 3NF PostgreSQL database schema and optimized query execution plans, leveraging B-Tree composite indexes to reduce complex join query latency by [X]%.",
            "estimated_duration": "1-2 weeks"
        },
        {
            "title": "ACID-Compliant Financial Ledger with Row-Level Locking",
            "goal": "Build a transactional double-entry accounting ledger guaranteeing zero balance anomalies under concurrent operations.",
            "difficulty": "Intermediate",
            "primary_missing_skill": "PostgreSQL",
            "default_complementary_tech": ["REST APIs", "Docker", "SQL"],
            "feature_checklist": [
                "Implement strict ACID transaction blocks with SELECT ... FOR UPDATE row-level locking",
                "Configure PostgreSQL transaction isolation levels (Read Committed vs Repeatable Read)",
                "Build double-entry ledger bookkeeping where debits and credits strictly balance to zero",
                "Simulate high-concurrency race conditions (simultaneous withdrawals) with zero double-spending",
                "Implement PostgreSQL audit trigger tracking historical row modifications with timestamps"
            ],
            "resume_bullet_template": "Built an ACID-compliant transaction ledger service using PostgreSQL with pessimistic row-level locking, preventing race conditions across [X,000+] simulated concurrent financial transfers.",
            "estimated_duration": "2 weeks"
        },
        {
            "title": "Full-Text Search & Geospatial Location Engine",
            "goal": "Implement advanced search with ranking, fuzzy matching, and geospatial proximity queries in PostgreSQL.",
            "difficulty": "Advanced",
            "primary_missing_skill": "PostgreSQL",
            "default_complementary_tech": ["PostGIS", "tsvector", "REST APIs"],
            "feature_checklist": [
                "Configure full-text search using tsvector, tsquery, and GIN indexes for fast term retrieval",
                "Implement fuzzy string matching and typo tolerance using the pg_trgm trigram extension",
                "Integrate PostGIS extension to store spatial coordinates and perform radius distance queries",
                "Build faceted search filtering products by location radius, category, and price range",
                "Benchmark search query performance against a dataset of 500,000+ indexed product records"
            ],
            "resume_bullet_template": "Developed a high-performance search and geolocation engine in PostgreSQL using GIN indexes and PostGIS, querying [500k+] records with fuzzy search in under [X ms].",
            "estimated_duration": "2-3 weeks"
        }
    ],

    "sql": [
        {
            "title": "Relational Data Analytics & Business Intelligence Sandbox",
            "goal": "Design a normalized database and write advanced analytical SQL queries answering business KPI questions.",
            "difficulty": "Beginner",
            "primary_missing_skill": "SQL",
            "default_complementary_tech": ["PostgreSQL / SQLite", "Python", "Git"],
            "feature_checklist": [
                "Design a relational schema with primary/foreign keys and referential integrity constraints",
                "Write analytical queries utilizing CTEs (WITH clauses), Window Functions, and subqueries",
                "Compute business metrics: monthly recurring revenue, customer retention, and cohort churn",
                "Inspect execution performance using EXPLAIN and add targeted indexes on filter columns",
                "Export clean query result views into automated reporting dashboards"
            ],
            "resume_bullet_template": "Authored advanced analytical SQL queries using CTEs, Window Functions, and aggregations to calculate core business metrics across [X00,000+] transactional records.",
            "estimated_duration": "1 week"
        },
        {
            "title": "E-Commerce Transaction Engine with Safe Concurrent Operations",
            "goal": "Build an inventory checkout system enforcing ACID transaction guarantees and deadlock avoidance.",
            "difficulty": "Intermediate",
            "primary_missing_skill": "SQL",
            "default_complementary_tech": ["PostgreSQL", "REST APIs", "Docker"],
            "feature_checklist": [
                "Implement transactional inventory reservations using explicit BEGIN/COMMIT transaction boundaries",
                "Use row-level locking (SELECT FOR UPDATE) to prevent overselling inventory under concurrent traffic",
                "Handle deadlocks gracefully with automated retry loops and exponential backoff",
                "Implement database audit logging via SQL triggers capturing all order state transitions",
                "Validate data integrity with check constraints and foreign key cascade rules"
            ],
            "resume_bullet_template": "Implemented transactional order checkout logic in SQL with row-level locking and ACID guarantees, eliminating race conditions across [X,000+] simulated concurrent purchases.",
            "estimated_duration": "2 weeks"
        },
        {
            "title": "Automated SQL Query Performance Optimizer & Index Analyzer",
            "goal": "Develop a diagnostic tool that parses slow query logs, profiles execution plans, and recommends indexes.",
            "difficulty": "Advanced",
            "primary_missing_skill": "SQL",
            "default_complementary_tech": ["Python", "PostgreSQL", "CLI"],
            "feature_checklist": [
                "Ingest and parse PostgreSQL/MySQL slow query log files into structured query patterns",
                "Automate EXPLAIN execution plan analysis detecting costly sequential table scans",
                "Recommend composite B-Tree or partial indexes based on WHERE and JOIN column frequencies",
                "Measure before-and-after query cost reduction in an automated benchmark report",
                "Package into an open-source CLI tool for developer database health audits"
            ],
            "resume_bullet_template": "Created an automated SQL query performance analyzer profiling execution plans, recommending indexing strategies that reduced query latency by [X]% across [N] complex database queries.",
            "estimated_duration": "2-3 weeks"
        }
    ],

    "system design": [
        {
            "title": "Scalable URL Shortener with Distributed ID Generation & Caching",
            "goal": "Architect a high-availability URL shortening service capable of handling millions of redirect requests.",
            "difficulty": "Intermediate",
            "primary_missing_skill": "System Design",
            "default_complementary_tech": ["Redis", "PostgreSQL", "Docker", "Base62"],
            "feature_checklist": [
                "Design Base62 hashing and distributed unique ID generator preventing collisions",
                "Implement multi-tier architecture with Redis caching for 99% of read redirect queries",
                "Set up database sharding or partitioning strategies for scalable write throughput",
                "Add API rate limiting, analytics tracking (click counts, referrers), and expiration TTLs",
                "Document architectural design diagram covering CDN, load balancer, cache, and database tiers"
            ],
            "resume_bullet_template": "Architected a high-throughput URL shortening service using [language] and Redis, designing Base62 distributed ID generation and caching to serve [X,000+ RPS] at sub-[Y ms] latency.",
            "estimated_duration": "2 weeks"
        },
        {
            "title": "Decoupled Notification Gateway with Circuit Breakers & Dead Letter Queues",
            "goal": "Design an enterprise notification dispatch system resilient against downstream third-party outages.",
            "difficulty": "Intermediate",
            "primary_missing_skill": "System Design",
            "default_complementary_tech": ["RabbitMQ / Redis Streams", "Docker", "REST APIs"],
            "feature_checklist": [
                "Implement Circuit Breaker pattern preventing cascade failures when email/SMS APIs go down",
                "Route persistently failing notification events to a Dead Letter Queue (DLQ) for manual inspection",
                "Support priority queues ensuring critical OTPs dispatch ahead of bulk marketing emails",
                "Implement idempotent message consumption ensuring users never receive duplicate messages",
                "Build monitoring dashboard displaying delivery success rates and queue backlog depths"
            ],
            "resume_bullet_template": "Designed a fault-tolerant notification microservice incorporating Circuit Breakers and Dead Letter Queues, guaranteeing zero message loss and [99.9%] delivery reliability under third-party downtime.",
            "estimated_duration": "2-3 weeks"
        },
        {
            "title": "Distributed In-Memory Key-Value Store with Consistent Hashing",
            "goal": "Construct a distributed cluster partitioning key-value data across nodes using consistent hashing.",
            "difficulty": "Advanced",
            "primary_missing_skill": "System Design",
            "default_complementary_tech": ["Consistent Hashing", "gRPC / HTTP", "Docker"],
            "feature_checklist": [
                "Implement consistent hashing ring with virtual nodes for even partition distribution",
                "Support dynamic node additions and removals with minimal key migration rebalancing",
                "Implement replication across successor nodes on the hash ring for fault tolerance",
                "Add node heartbeat health checks and automated partition failover handling",
                "Benchmark key distribution uniformity and lookup latency across a multi-node cluster"
            ],
            "resume_bullet_template": "Designed a distributed key-value store using consistent hashing with virtual nodes, achieving uniform key distribution across [N] server nodes with sub-[X ms] partition rebalancing.",
            "estimated_duration": "3 weeks"
        }
    ],

    "typescript": [
        {
            "title": "Fully Type-Safe REST API Client SDK with Generics & Zod Validation",
            "goal": "Build an open-source TypeScript SDK client providing end-to-end compile-time safety and runtime validation.",
            "difficulty": "Beginner",
            "primary_missing_skill": "TypeScript",
            "default_complementary_tech": ["Zod", "REST APIs", "Fetch / Axios"],
            "feature_checklist": [
                "Define strict domain types, generic API response wrappers, and discriminated unions",
                "Integrate Zod schema parsing for runtime response payload verification",
                "Implement type-safe HTTP client with automatic query param serialization and headers",
                "Support custom interceptors for token authentication refresh and retry logic",
                "Publish package with automated .d.ts type declaration generation and comprehensive tests"
            ],
            "resume_bullet_template": "Developed an open-source, fully type-safe TypeScript API client using generic types and Zod validation, eliminating runtime type errors across [N] API endpoints.",
            "estimated_duration": "1-2 weeks"
        },
        {
            "title": "Full-Stack Project Management Kanban Board in TypeScript",
            "goal": "Build a responsive Kanban board with shared TypeScript models between frontend and backend.",
            "difficulty": "Intermediate",
            "primary_missing_skill": "TypeScript",
            "default_complementary_tech": ["React", "Node.js / Express", "PostgreSQL"],
            "feature_checklist": [
                "Share single-source-of-truth TypeScript interfaces and DTOs across frontend and backend",
                "Implement drag-and-drop task card reordering with optimistic UI updates",
                "Build REST/WebSocket endpoints with strict TypeScript parameter typing and validation",
                "Utilize advanced TypeScript utility types (Omit, Pick, Partial, Record) in state management",
                "Achieve 100% strict-mode type compliance with zero 'any' escape hatches"
            ],
            "resume_bullet_template": "Built a full-stack Kanban productivity application using TypeScript, React, and Node.js with end-to-end type safety, supporting drag-and-drop task management for [N] active projects.",
            "estimated_duration": "2 weeks"
        },
        {
            "title": "Extensible Rule-Based Workflow Engine with TypeScript AST",
            "goal": "Create a type-safe business rules evaluation engine with dynamic condition AST parsing.",
            "difficulty": "Advanced",
            "primary_missing_skill": "TypeScript",
            "default_complementary_tech": ["AST Parsing", "Node.js", "Jest"],
            "feature_checklist": [
                "Implement Abstract Syntax Tree (AST) parser representing conditional rule logic",
                "Leverage TypeScript conditional types and mapped types for schema inference",
                "Build execution pipeline evaluating multi-step business logic against input payloads",
                "Include unit test suite covering complex boolean operator precedence and edge cases",
                "Provide detailed execution trace showing which conditions evaluated to true/false"
            ],
            "resume_bullet_template": "Constructed an extensible business rule evaluation engine in TypeScript utilizing AST parsing and mapped types, processing complex validation rules in sub-[X ms] per transaction.",
            "estimated_duration": "2-3 weeks"
        }
    ],

    "react": [
        {
            "title": "Interactive Personal Finance & Budget Tracker Dashboard",
            "goal": "Build a responsive single-page finance dashboard with custom hooks, chart analytics, and local persistence.",
            "difficulty": "Beginner",
            "primary_missing_skill": "React",
            "default_complementary_tech": ["JavaScript", "HTML/CSS", "Chart.js"],
            "feature_checklist": [
                "Create modular reusable UI components (Income/Expense forms, summary cards, chart views)",
                "Develop custom React hooks (useLocalStorage, useDebounce, useCurrencyFormatter)",
                "Integrate interactive data visualization graphs (spending breakdown, monthly trends)",
                "Implement dynamic category filtering, search, and sorting of transaction histories",
                "Ensure fully responsive layout across mobile and desktop viewport sizes"
            ],
            "resume_bullet_template": "Built a responsive personal finance dashboard in React using custom hooks and state management, providing dynamic budget analytics and chart visualizations for [N] expense categories.",
            "estimated_duration": "1-2 weeks"
        },
        {
            "title": "Real-Time Collaborative Markdown Editor & Live Previewer",
            "goal": "Develop a split-screen markdown workspace with syntax highlighting, word metrics, and PDF export.",
            "difficulty": "Intermediate",
            "primary_missing_skill": "React",
            "default_complementary_tech": ["TypeScript", "WebSockets / Web Workers", "Tailwind CSS"],
            "feature_checklist": [
                "Implement synchronized dual-pane scroll between markdown editor and parsed HTML preview",
                "Offload markdown parsing to a Web Worker to ensure 60 FPS typing without UI lag",
                "Add code syntax highlighting, table generation, and math equation KaTeX rendering",
                "Support document export to PDF and sanitized HTML downloads",
                "Implement autosave to browser storage and keyboard shortcuts for formatting"
            ],
            "resume_bullet_template": "Developed a real-time markdown editor in React with Web Worker parsing, achieving [60 FPS] lag-free rendering and supporting dual-pane synchronized scrolling and PDF exports.",
            "estimated_duration": "2 weeks"
        },
        {
            "title": "High-Performance Virtualized Data Grid (100k+ Rows)",
            "goal": "Create a high-performance virtualized table component rendering massive datasets smoothly at 60 FPS.",
            "difficulty": "Advanced",
            "primary_missing_skill": "React",
            "default_complementary_tech": ["React Window / Virtual", "TypeScript", "CSS Grid"],
            "feature_checklist": [
                "Implement windowing/virtualization rendering only rows visible in the viewport DOM",
                "Support multi-column sorting, column resizing, and pinned header/column positions",
                "Implement debounced fuzzy search across 100,000+ in-memory data rows",
                "Benchmark rendering performance and memory footprint with React Profiler",
                "Ensure full keyboard navigation accessibility (ARIA grid standards)"
            ],
            "resume_bullet_template": "Architected a virtualized data table component in React rendering [100,000+] records at [60 FPS], reducing DOM node count by [95%] and initial render time to under [X0 ms].",
            "estimated_duration": "2-3 weeks"
        }
    ],

    "aws": [
        {
            "title": "Serverless Document Ingestion & Image Resizing Pipeline",
            "goal": "Construct an event-driven serverless pipeline on AWS automatically generating image variants upon upload.",
            "difficulty": "Beginner",
            "primary_missing_skill": "AWS",
            "default_complementary_tech": ["AWS S3", "AWS Lambda", "Python / Node", "IAM"],
            "feature_checklist": [
                "Configure Amazon S3 bucket with secure access policies and event notifications",
                "Implement AWS Lambda function triggered on S3 object creation to generate thumbnails",
                "Configure least-privilege IAM roles and policies for Lambda execution and S3 read/write",
                "Store image metadata and processed asset URLs in Amazon DynamoDB",
                "Write automated test script uploading sample images and asserting generated variants"
            ],
            "resume_bullet_template": "Built an event-driven serverless image processing pipeline using AWS Lambda and S3, automatically processing [X,000+] media assets with zero dedicated server management costs.",
            "estimated_duration": "1-2 weeks"
        },
        {
            "title": "Containerized Web App on AWS ECS Fargate with Application Load Balancer",
            "goal": "Deploy a containerized application to AWS ECS Fargate with automated load balancing and cloud monitoring.",
            "difficulty": "Intermediate",
            "primary_missing_skill": "AWS",
            "default_complementary_tech": ["AWS ECS", "AWS Fargate", "ALB", "Docker", "CloudWatch"],
            "feature_checklist": [
                "Build and push production Docker images to Amazon Elastic Container Registry (ECR)",
                "Define ECS Task Definitions and deploy container tasks onto serverless AWS Fargate",
                "Provision Application Load Balancer (ALB) with SSL certificate and target group health checks",
                "Set up CloudWatch Alarms monitoring CPU/Memory utilization and error rate thresholds",
                "Connect container application to a multi-AZ Amazon RDS PostgreSQL database instance"
            ],
            "resume_bullet_template": "Deployed a containerized web application onto AWS ECS Fargate behind an Application Load Balancer, configuring CloudWatch monitoring and automated target group health recovery.",
            "estimated_duration": "2 weeks"
        },
        {
            "title": "Infrastructure-as-Code Multi-Tier Cloud Deployment with Terraform",
            "goal": "Automate reproducible provisioning of a production-ready AWS VPC, ECS cluster, and RDS database using Terraform.",
            "difficulty": "Advanced",
            "primary_missing_skill": "AWS",
            "default_complementary_tech": ["Terraform", "AWS VPC", "AWS RDS", "CI/CD"],
            "feature_checklist": [
                "Author modular Terraform code provisioning private/public subnets across 2 Availability Zones",
                "Configure NAT Gateways, Internet Gateways, and secure route table associations",
                "Provision managed Amazon RDS database in isolated private database subnets",
                "Store Terraform remote state in S3 with state locking via DynamoDB",
                "Integrate GitHub Actions workflow automating 'terraform plan' and 'terraform apply' checks"
            ],
            "resume_bullet_template": "Provisioned a multi-tier AWS cloud infrastructure using Terraform, automating VPC networking, ECS Fargate clusters, and RDS databases with [100%] reproducible code-defined state.",
            "estimated_duration": "3 weeks"
        }
    ],

    "ci/cd": [
        {
            "title": "Automated Lint, Test & Coverage Gate with GitHub Actions",
            "goal": "Implement an automated CI pipeline that tests code, checks formatting, and enforces minimum coverage thresholds.",
            "difficulty": "Beginner",
            "primary_missing_skill": "CI/CD",
            "default_complementary_tech": ["GitHub Actions", "Git", "Pytest / Jest", "Linter"],
            "feature_checklist": [
                "Configure GitHub Actions workflow triggered on pull requests and commits to main",
                "Run automated unit test suites with coverage reporting (Codecov/Coveralls)",
                "Enforce code style standards using linters and formatters (e.g. Flake8/ESLint/Prettier)",
                "Block pull request merging automatically if tests fail or coverage drops below 80%",
                "Cache dependency package managers (pip/npm) to minimize build duration"
            ],
            "resume_bullet_template": "Implemented automated CI workflows with GitHub Actions enforcing linting, unit testing, and [80%+] code coverage gates on every pull request, eliminating broken main branch builds.",
            "estimated_duration": "1 week"
        },
        {
            "title": "Multi-Stage Docker Build & Automated Deployment Pipeline",
            "goal": "Build a continuous delivery pipeline packaging Docker images and deploying automatically to staging on merge.",
            "difficulty": "Intermediate",
            "primary_missing_skill": "CI/CD",
            "default_complementary_tech": ["Docker", "GitHub Actions", "Cloud Hosting"],
            "feature_checklist": [
                "Automate multi-stage Docker image builds with caching in GitHub Actions",
                "Publish versioned container images to container registry with Git commit SHA tags",
                "Deploy automatically to a staging preview environment on main branch merge",
                "Integrate automated smoke test verification against deployed staging endpoints",
                "Configure Discord / Slack webhook notifications on deployment success or failure"
            ],
            "resume_bullet_template": "Built an automated continuous delivery pipeline using GitHub Actions and Docker, reducing release deployment time from [X minutes] to [Y seconds] with zero manual steps.",
            "estimated_duration": "2 weeks"
        },
        {
            "title": "Automated Security Scanning & Zero-Downtime Rollout Pipeline",
            "goal": "Create a security-first deployment pipeline with vulnerability scanning, secret detection, and automated rollback.",
            "difficulty": "Advanced",
            "primary_missing_skill": "CI/CD",
            "default_complementary_tech": ["Trivy", "SonarQube", "GitHub Actions", "Docker"],
            "feature_checklist": [
                "Integrate container vulnerability scanning with Trivy to fail builds on CVE high/critical",
                "Automate static application security testing (SAST) and secret leak detection",
                "Implement semantic versioning (SemVer) and automated changelog release note generation",
                "Execute Blue-Green or canary deployment to production server with automated rollback",
                "Establish signed artifact verification ensuring only audited images deploy to production"
            ],
            "resume_bullet_template": "Engineered an enterprise DevSecOps pipeline with Trivy vulnerability scanning and automated rollouts, screening [100%] of container builds and securing production releases.",
            "estimated_duration": "2-3 weeks"
        }
    ],

    "data structures & algorithms": [
        {
            "title": "Interactive Algorithm Visualizer & Performance Benchmark Sandbox",
            "goal": "Build an interactive visualizer demonstrating sorting, pathfinding, and tree traversal algorithms in real time.",
            "difficulty": "Beginner",
            "primary_missing_skill": "Data Structures & Algorithms",
            "default_complementary_tech": ["JavaScript / Python", "HTML/CSS / Canvas", "Git"],
            "feature_checklist": [
                "Implement step-by-step visual animations for Quick Sort, Merge Sort, and Heap Sort",
                "Build interactive grid pathfinding visualizer comparing Dijkstra and A* algorithms",
                "Add speed slider, array size adjuster, and real-time comparison/swap operation counter",
                "Benchmark and plot time/space complexity curves across random, sorted, and reversed inputs",
                "Ensure clean modular object-oriented code architecture separating algorithms from UI rendering"
            ],
            "resume_bullet_template": "Developed an interactive algorithm visualizer animating Dijkstra, A*, and sorting algorithms in real time, benchmarking comparative operations across datasets of [10,000+] elements.",
            "estimated_duration": "1-2 weeks"
        },
        {
            "title": "High-Performance In-Memory Search Engine with Trie & Levenshtein Distance",
            "goal": "Develop an in-memory autocomplete and spell-correct search service using Trie data structures.",
            "difficulty": "Intermediate",
            "primary_missing_skill": "Data Structures & Algorithms",
            "default_complementary_tech": ["Trie", "Hash Maps", "REST APIs"],
            "feature_checklist": [
                "Implement Prefix Tree (Trie) supporting O(k) prefix lookups across 100,000+ dictionary terms",
                "Incorporate Levenshtein distance dynamic programming algorithm for fuzzy spell-correction",
                "Rank suggestions by search term frequency weights using a Min-Heap top-K selector",
                "Expose REST API endpoint delivering instant autocomplete results in sub-5ms",
                "Write comprehensive test suite validating prefix queries, deletions, and edge cases"
            ],
            "resume_bullet_template": "Engineered an in-memory autocomplete search engine using Trie and Min-Heap structures, delivering fuzzy search recommendations across [100k+] terms with sub-[5ms] response latency.",
            "estimated_duration": "2 weeks"
        },
        {
            "title": "High-Efficiency Graph Routing Engine with Spatial Indexing",
            "goal": "Build a graph-based transit routing engine calculating shortest paths on real-world city road networks.",
            "difficulty": "Advanced",
            "primary_missing_skill": "Data Structures & Algorithms",
            "default_complementary_tech": ["Graph Theory", "Adjacency Lists", "Binary Heap", "REST APIs"],
            "feature_checklist": [
                "Model large-scale street networks using optimized adjacency lists and spatial coordinate nodes",
                "Implement bidirectional Dijkstra and A* search using binary priority queues for fast routing",
                "Implement spatial bounding box indexing (R-Tree / QuadTree) to locate nearest road nodes",
                "Handle dynamic edge cost penalties simulating real-time traffic congestion bottlenecks",
                "Benchmark memory footprint and calculate route paths across 50,000+ graph vertices in sub-20ms"
            ],
            "resume_bullet_template": "Developed a graph transit routing engine using bidirectional A* search and priority queues, computing optimal paths across [50,000+] vertices in under [15 ms].",
            "estimated_duration": "2-3 weeks"
        }
    ]
}


def _select_complementary_skills(
    candidate_skills: List[str],
    excluded_missing_skill: str,
    default_tech: List[str],
    max_count: int = 3
) -> List[str]:
    """
    Selects 1 to 3 skills the candidate already possesses that synergize with the missing skill.
    Falls back gracefully to default complementary tech if the candidate has few detected skills.
    """
    clean_target = excluded_missing_skill.strip().lower()
    candidate_clean = [
        s.strip() for s in (candidate_skills or [])
        if s and str(s).strip() and s.strip().lower() != clean_target
    ]

    selected: List[str] = []

    # Priority matches: match high-utility candidate skills
    priority_order = [
        "python", "javascript", "react", "java", "sql", "postgresql", "node.js",
        "html", "css", "c++", "c#", "go", "docker", "git", "rest apis"
    ]

    for p in priority_order:
        for cs in candidate_clean:
            if cs.lower() == p and cs not in selected:
                selected.append(cs)
                if len(selected) >= max_count:
                    return selected

    # Add other candidate skills
    for cs in candidate_clean:
        if cs not in selected:
            selected.append(cs)
            if len(selected) >= max_count:
                return selected

    # If still fewer than max_count, backfill with default complementary tech
    for dt in default_tech:
        if dt not in selected and dt.lower() != clean_target:
            selected.append(dt)
            if len(selected) >= max_count:
                break

    return selected or ["Git", "REST APIs"]


def _synthesize_dynamic_project_ideas(
    missing_skill: str,
    candidate_skills: List[str],
    role_name: Optional[str] = None
) -> List[Dict[str, Any]]:
    """
    Synthesizes 2 to 3 tailored portfolio project ideas for ANY missing skill not in the static catalog,
    seamlessly integrating skills the student already possesses.
    """
    clean_skill = missing_skill.strip()
    leveraged = _select_complementary_skills(candidate_skills, clean_skill, ["Git", "REST APIs", "Python", "SQL"], max_count=2)
    leveraged_str = " & ".join(leveraged) if leveraged else "Core Web Technologies"

    # Project 1: Beginner / Hands-on Foundation
    idea1 = {
        "title": f"Applied {clean_skill} Integration Sandbox with {leveraged[0] if leveraged else 'REST API'}",
        "goal": f"Build a practical hands-on application demonstrating core {clean_skill} fundamentals integrated with {leveraged[0] if leveraged else 'a backend service'}.",
        "difficulty": "Beginner",
        "primary_missing_skill": clean_skill,
        "tech_stack": [clean_skill] + leveraged[:2],
        "existing_skills_leveraged": [s for s in leveraged if s.lower() != clean_skill.lower()],
        "feature_checklist": [
            f"Set up development environment and establish clean project architecture for {clean_skill}",
            f"Implement core functional features leveraging {clean_skill} to process real-world domain inputs",
            f"Integrate {clean_skill} seamlessly with existing {leveraged[0] if leveraged else 'data pipeline'} components",
            f"Write unit and integration tests verifying expected {clean_skill} behavior and error handling",
            "Document architecture overview, setup instructions, and design trade-offs in README"
        ],
        "resume_bullet_template": f"Developed an applied [{clean_skill} system/application] leveraging {clean_skill} and {leveraged[0] if leveraged else '[technology]'}, delivering [core feature/service] that achieved [X]% improved [efficiency/accuracy].",
        "estimated_duration": "1-2 weeks"
    }

    # Project 2: Intermediate / Production Pattern
    idea2 = {
        "title": f"Production-Ready {clean_skill} Service with {leveraged_str}",
        "goal": f"Develop an end-to-end, production-patterned application utilizing {clean_skill} to solve a real-world placement role challenge.",
        "difficulty": "Intermediate",
        "primary_missing_skill": clean_skill,
        "tech_stack": [clean_skill] + leveraged + (["Docker"] if "Docker" not in leveraged and clean_skill.lower() != "docker" else []),
        "existing_skills_leveraged": [s for s in leveraged if s.lower() != clean_skill.lower()],
        "feature_checklist": [
            f"Architect modular application service incorporating industry-standard {clean_skill} design patterns",
            f"Implement robust error recovery, structured logging, and input validation for {clean_skill}",
            f"Optimize throughput and latency by tuning {clean_skill} configuration parameters",
            f"Automate deployment and test execution via GitHub Actions CI/CD workflows",
            f"Benchmark response times and resource utilization across [X,000] simulated requests"
        ],
        "resume_bullet_template": f"Architected a production-grade [service/module] integrating {clean_skill} with {leveraged_str}, handling [X,000+] requests daily with [Y ms] latency and [Z]% uptime.",
        "estimated_duration": "2 weeks"
    }

    # Project 3: Advanced / Scalable Architecture
    idea3 = {
        "title": f"High-Throughput Enterprise {clean_skill} Platform",
        "goal": f"Construct an advanced, scalable platform showcasing high availability, monitoring, and deep mastery of {clean_skill}.",
        "difficulty": "Advanced",
        "primary_missing_skill": clean_skill,
        "tech_stack": [clean_skill] + leveraged + ["Monitoring", "CI/CD"],
        "existing_skills_leveraged": [s for s in leveraged if s.lower() != clean_skill.lower()],
        "feature_checklist": [
            f"Implement high-concurrency event handling or data processing architecture centered around {clean_skill}",
            f"Configure automated healthcheck probes, metrics instrumentation, and alerting dashboards",
            f"Perform load testing under concurrent stress, profiling memory and CPU bottlenecks",
            f"Ensure zero-downtime deployment capabilities with automated rollback mechanisms",
            "Publish comprehensive technical documentation and performance benchmarks"
        ],
        "resume_bullet_template": f"Engineered a scalable enterprise platform using {clean_skill} and {leveraged[0] if leveraged else '[stack]'}, scaling to [X,000+] concurrent operations with [99.9%] reliability and automated health monitoring.",
        "estimated_duration": "2-3 weeks"
    }

    return [idea1, idea2, idea3]


def suggest_portfolio_projects_for_skill(
    skill_name: str,
    candidate_skills: Optional[List[str]] = None,
    role_name: Optional[str] = None
) -> List[Dict[str, Any]]:
    """
    Suggests 2 to 3 portfolio project ideas tailored to close a specific missing skill gap,
    incorporating skills the student already possesses into the suggested tech stack.

    Parameters:
        skill_name: The missing skill to bridge (e.g. "Docker", "Redis", "TypeScript").
        candidate_skills: Skills the student already has (e.g. ["Python", "SQL", "Git"]).
        role_name: Optional target job role context (e.g. "Software Developer", "Data Analyst").

    Returns:
        List of 2 to 3 project idea dictionaries, each containing:
        - title: Project title
        - goal: One-line project goal
        - tech_stack: Suggested technologies combining the missing skill + student's existing skills
        - existing_skills_leveraged: Student's existing skills built upon
        - feature_checklist: List of 3-5 functional milestones
        - difficulty: "Beginner", "Intermediate", or "Advanced"
        - resume_bullet_template: ATS-ready resume bullet point with placeholders
        - estimated_duration: Estimated timeline to complete
    """
    if not skill_name or not str(skill_name).strip():
        return []

    clean_skill = str(skill_name).strip()
    norm_skill = clean_skill.lower()

    # Find matching curated catalog entry if available
    catalog_key = None
    for k in CURATED_PORTFOLIO_PROJECTS_CATALOG:
        if k == norm_skill or norm_skill in k or k in norm_skill:
            catalog_key = k
            break

    cand_skills = candidate_skills or []

    if catalog_key:
        curated_list = CURATED_PORTFOLIO_PROJECTS_CATALOG[catalog_key]
        customized_projects: List[Dict[str, Any]] = []

        for item in curated_list:
            # Weave in candidate's existing skills into tech stack
            default_comp = item.get("default_complementary_tech", [])
            leveraged_skills = _select_complementary_skills(cand_skills, clean_skill, default_comp, max_count=2)

            # Combined tech stack: primary missing skill first, then leveraged student skills, then remaining tech
            tech_stack = [clean_skill] + [s for s in leveraged_skills if s.lower() != clean_skill.lower()]
            for dt in default_comp:
                if dt not in tech_stack and dt.lower() != clean_skill.lower() and len(tech_stack) < 4:
                    tech_stack.append(dt)

            customized_projects.append({
                "title": item["title"],
                "goal": item["goal"],
                "difficulty": item["difficulty"],
                "primary_missing_skill": clean_skill,
                "tech_stack": tech_stack,
                "existing_skills_leveraged": [s for s in leveraged_skills if s.lower() != clean_skill.lower()],
                "feature_checklist": list(item["feature_checklist"]),
                "resume_bullet_template": item["resume_bullet_template"],
                "estimated_duration": item.get("estimated_duration", "2 weeks")
            })

        # Return 2 to 3 project ideas
        return customized_projects[:3]

    # Otherwise synthesize 3 tailored dynamic project ideas
    return _synthesize_dynamic_project_ideas(clean_skill, cand_skills, role_name)


def generate_portfolio_project_recommendations(
    missing_skills: List[Any],
    candidate_skills: Optional[List[str]] = None,
    role_name: Optional[str] = None,
    max_skills: int = 5
) -> Dict[str, Any]:
    """
    Generates a full portfolio project recommendation report across a student's missing skills.

    Returns:
    - recommendations_by_skill: Dict mapping each missing skill to its 2-3 project ideas
    - total_projects_suggested: Total number of project ideas generated
    - prioritized_portfolio_projects: Flat list of top recommended project ideas
    - student_skills_leveraged: Unique list of student's current skills incorporated across projects
    """
    cand_skills = candidate_skills or []
    recommendations_by_skill: Dict[str, List[Dict[str, Any]]] = {}
    prioritized_projects: List[Dict[str, Any]] = []
    all_leveraged: Set[str] = set()

    # Normalize missing skills list (handles list of strings or list of dicts from skill_gap)
    parsed_skills: List[str] = []
    for item in missing_skills:
        if isinstance(item, dict):
            s_name = item.get("skill") or item.get("missing_skill") or item.get("name")
            if s_name:
                parsed_skills.append(str(s_name).strip())
        elif isinstance(item, str) and item.strip():
            parsed_skills.append(item.strip())

    # Deduplicate while preserving order
    seen: Set[str] = set()
    deduped_skills: List[str] = []
    for s in parsed_skills:
        if s.lower() not in seen:
            seen.add(s.lower())
            deduped_skills.append(s)

    for skill in deduped_skills[:max_skills]:
        ideas = suggest_portfolio_projects_for_skill(skill, cand_skills, role_name)
        if ideas:
            recommendations_by_skill[skill] = ideas
            for idea in ideas:
                prioritized_projects.append(idea)
                for ls in idea.get("existing_skills_leveraged", []):
                    all_leveraged.add(ls)

    return {
        "role_name": role_name or "Target Placement Profile",
        "missing_skills_evaluated": deduped_skills[:max_skills],
        "total_skills_with_projects": len(recommendations_by_skill),
        "total_projects_suggested": len(prioritized_projects),
        "recommendations_by_skill": recommendations_by_skill,
        "prioritized_portfolio_projects": prioritized_projects,
        "student_skills_leveraged": sorted(list(all_leveraged)),
    }


def enrich_skill_gaps_with_portfolio_projects(
    skill_gaps: List[Dict[str, Any]],
    candidate_skills: Optional[List[str]] = None,
    role_name: Optional[str] = None
) -> List[Dict[str, Any]]:
    """
    Enriches each skill gap dictionary in a list with a `portfolio_project_ideas` key
    containing 2 to 3 targeted project ideas, ready for template display and API responses.
    """
    if not isinstance(skill_gaps, list):
        return []

    enriched = []
    cand_skills = candidate_skills or []

    for item in skill_gaps:
        if not isinstance(item, dict):
            enriched.append(item)
            continue

        item_copy = dict(item)
        skill_name = item.get("skill") or item.get("missing_skill") or ""

        if skill_name:
            ideas = suggest_portfolio_projects_for_skill(skill_name, cand_skills, role_name)
            item_copy["portfolio_project_ideas"] = ideas
            item_copy["has_portfolio_projects"] = len(ideas) > 0
            item_copy["portfolio_projects_count"] = len(ideas)
        else:
            item_copy["portfolio_project_ideas"] = []
            item_copy["has_portfolio_projects"] = False
            item_copy["portfolio_projects_count"] = 0

        enriched.append(item_copy)

    return enriched
