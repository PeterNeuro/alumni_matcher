# USYD ICT Workflow Analysis: Requirements and Development Constraints

## Executive Summary

The University of Sydney ICT department has established a sophisticated, enterprise-grade development and deployment workflow for Flask applications. This analysis examines the AI Research Translation Hub (ARTH) template project to identify the requirements and constraints for developing new applications within their framework.

## Project Overview

The provided template is a minimal Flask "Hello World" application that serves as a foundation for building AI-powered research translation tools. The project demonstrates USYD ICT's standardized approach to application development, containerization, infrastructure management, and deployment.

**Project Purpose**: Sophisticated AI workflows to help identify translational opportunities from research outputs, including:
- Matching research capabilities with industry R&D needs using semantic clustering
- Analyzing societal impact of research using Clarivate frameworks  
- Connecting researchers with investors through embedding-based matching algorithms



## Technical Architecture

### Application Stack
- **Runtime**: Python 3.13
- **Framework**: Flask (minimal configuration)
- **Database**: PostgreSQL (AWS RDS Aurora Serverless)
- **Containerization**: Docker with multi-stage builds
- **Orchestration**: AWS ECS Fargate
- **Load Balancing**: Application Load Balancer (ALB)
- **Authentication**: AWS Cognito with Okta OIDC integration

### Infrastructure Components
- **Compute**: AWS ECS Fargate containers
- **Database**: RDS Aurora PostgreSQL cluster with auto-scaling
- **Authentication**: Cognito User Pools with Okta federation
- **Monitoring**: CloudWatch logs and metrics
- **Security**: IAM roles, security groups, and secrets management
- **Networking**: VPC with proper security group configurations

### Development Environment
- **Local Development**: Docker Compose with PostgreSQL
- **Port Configuration**: Application runs on port 8000
- **Database Access**: Environment variables for database connection
- **Volume Mounting**: Support for persistent data and development workflows


## CI/CD Pipeline Requirements

### GitHub Workflows
The workflow uses sophisticated GitHub Actions with three deployment environments:
- **Development** (`release/dev` branch)
- **Test** (`release/test` branch) 
- **Production** (`release/prod` branch)

### Deployment Process
1. **Change Management**: Automated change request creation and closure
2. **Container Build**: Docker image build and push to AWS ECR
3. **Security Scanning**: Snyk vulnerability scanning (soft-fail mode)
4. **Infrastructure Planning**: Terraform plan generation and validation
5. **Infrastructure Deployment**: Terraform apply with state management
6. **Service Deployment**: ECS service update with new container image

### Required GitHub Secrets and Variables
- **Vault Integration**: HashiCorp Vault for secrets management
- **Okta Credentials**: Client ID and secret for OIDC integration
- **AWS Permissions**: Deployment roles and ECR access
- **Terraform State**: S3 backend configuration

### Workflow Dependencies
- **Shared Workflows**: Uses `sydney-uni-ict/dad-github-workflows@v10.8`
- **Terraform Modules**: Uses `sydney-uni-ict/terraform-modules@v10.8.19`
- **Security Scanning**: Integrated Snyk scanning for containers and infrastructure


## Development Constraints and Requirements

### Mandatory Project Structure
```
project-root/
├── .github/workflows/          # CI/CD pipeline definitions
│   ├── deploy_dev.yaml
│   ├── deploy_test.yaml
│   └── deploy_prod.yaml
├── app/                        # Application code
│   ├── src/                    # Source code directory
│   │   ├── app.py             # Main Flask application
│   │   ├── requirements.txt    # Python dependencies
│   │   └── .gitignore         # Git ignore rules
│   ├── Dockerfile             # Container definition
│   ├── docker-compose.yaml    # Local development setup
│   └── README.md              # Application documentation
└── tf/                        # Terraform infrastructure
    ├── main.tf                # Core infrastructure
    ├── main_ecs.tf           # ECS configuration
    ├── variables.tf          # Input variables
    ├── locals.tf             # Local values
    ├── provider.tf           # AWS provider config
    ├── versions.tf           # Version constraints
    └── README.md             # Infrastructure docs
```

### Application Code Requirements

#### Flask Application Constraints
- **Host Binding**: Must bind to `0.0.0.0` for container compatibility
- **Port**: Must use port 8000 (hardcoded in infrastructure)
- **Database Integration**: Must support PostgreSQL via environment variables
- **Health Checks**: Should implement health check endpoints for ALB
- **Logging**: Must use structured logging compatible with CloudWatch

#### Environment Variables (Required)
- `DB_HOST`: Database hostname (provided by RDS module)
- `DB_NAME`: Database name (provided by RDS module)  
- `DB_PORT`: Database port (provided by RDS module)
- `DB_USER`: Database username (from AWS Secrets Manager)
- `DB_PASS`: Database password (from AWS Secrets Manager)

#### Python Dependencies
- **Base Requirements**: Flask (minimum)
- **Database**: Must include PostgreSQL adapter (psycopg2 or equivalent)
- **Additional**: Any application-specific dependencies in requirements.txt


### Infrastructure Requirements

#### Terraform Configuration Constraints
- **Module Source**: Must use `sydney-uni-ict/terraform-modules@v10.8.19`
- **Provider Versions**: 
  - AWS Provider: `5.97.0`
  - External Provider: `2.3.5`
  - Local Provider: `2.5.2`
- **Backend**: S3 with state locking in `ap-southeast-2` region
- **Deployment Role**: Must assume `usyd-{app_code}-tf` IAM role

#### Naming Conventions (Critical)
- **App Code**: 4-character lowercase identifier (e.g., "arth")
- **Resource Prefix**: `{ENV_PREFIX}{APP_CODE}` (e.g., "DARTH", "TARTH", "PARTH")
- **Domain Prefix**: Kebab-case application name for URLs
- **Container Name**: "main" (hardcoded)
- **Repository Name**: Must match GitHub repository name

#### Required AWS Tags (Mandatory)
```
uni:billing:support: "silver usyd"
uni:operations:backup: "yearly"  
uni:operations:role: "app"
uni:operations:systempriority: "p3"
uni:billing:costcentre: "65351"
uni:operations:security: "hcf"
uni:billing:program: "psu"
uni:operations:appowner: "ict.specialistacademicservices@sydney.edu.au"
uni:billing:application: {app_code}
uni:billing:appname: {app_name}
uni:operations:reponame: {repo_name}
```

#### Database Configuration
- **Engine**: PostgreSQL (Aurora Serverless v2)
- **Capacity Scaling**:
  - Dev/Test: 0.0 - 1.0 ACU (can scale to zero)
  - Production: 1.0 - 1.0 ACU (always running)
- **Backup**: Automated with yearly retention policy
- **Security**: Encrypted at rest, VPC security groups


### Authentication and Security Requirements

#### Cognito Integration (Mandatory)
- **User Pool**: Automatically created with Okta OIDC federation
- **Domain**: Uses application FQDN for Cognito domain prefix
- **Callback URLs**: `https://{fqdn}/oauth2/idpresponse`
- **Preview Mode**: Enabled for non-production environments

#### Okta Configuration (Required)
- **Client Credentials**: Must be stored in HashiCorp Vault
- **Vault Path**: `kv/data/dad/{app_code}/{environment}/okta`
- **Required Fields**: `client_id` and `client_secret`
- **OIDC Integration**: Automatic federation with Cognito

#### Application Load Balancer Security
- **HTTPS Only**: All traffic must use HTTPS
- **Cognito Authentication**: ALB handles authentication before routing
- **Security Groups**: Automatic configuration for HTTPS and database access
- **Domain**: Automatic SSL certificate management

#### Secrets Management
- **Database Credentials**: Automatically managed by RDS and synced to Vault
- **Application Secrets**: Must use AWS Secrets Manager or Vault
- **Environment Variables**: Non-sensitive configuration only
- **IAM Permissions**: Least privilege access with permissions boundaries


### Operational Requirements

#### Monitoring and Logging
- **CloudWatch Logs**: Centralized logging with structured format
- **Log Group**: `/{app_code}/{resource_prefix}`
- **OpenTelemetry**: Automatic instrumentation for distributed tracing
- **Health Checks**: ALB health checks on application endpoints
- **Metrics**: Custom CloudWatch metrics for application monitoring

#### Deployment Environments
- **Development**: `{app_code}.dev.sydney.edu.au`
- **Test**: `{app_code}.test.sydney.edu.au`  
- **Production**: `{app_code}.sydney.edu.au`
- **Branch Mapping**: 
  - `release/dev` → Development
  - `release/test` → Test
  - `release/prod` → Production

#### Scaling and Performance
- **ECS Fargate**: Automatic container management
- **Auto Scaling**: Based on CPU/memory utilization
- **Database Scaling**: Aurora Serverless v2 automatic scaling
- **Load Balancing**: Application Load Balancer with health checks
- **Regional Deployment**: Asia Pacific (Sydney) region


## Development Workflow and Best Practices

### Local Development Setup
1. **Clone Template**: Start with the ARTH template repository
2. **Update Configuration**: Modify app code, names, and domain prefixes
3. **Local Testing**: Use `docker-compose up` for full stack testing
4. **Database Setup**: PostgreSQL container with initialization scripts
5. **Port Access**: Application available at `http://127.0.0.1:8000`

### Code Development Guidelines
- **Flask Structure**: Keep application code in `app/src/`
- **Dependencies**: Update `requirements.txt` for new packages
- **Environment**: Use environment variables for configuration
- **Database**: Implement proper connection pooling and error handling
- **Logging**: Use structured logging for CloudWatch compatibility

### Testing Requirements
- **Local Testing**: Must work with Docker Compose setup
- **Database Integration**: Test with PostgreSQL (not SQLite)
- **Health Checks**: Implement `/health` endpoint for ALB
- **Security**: Test authentication flows with Cognito
- **Performance**: Consider Aurora Serverless scaling behavior

### Deployment Process
1. **Feature Development**: Work on feature branches
2. **Pull Request**: Code review and automated testing
3. **Release Branch**: Merge to appropriate release branch
4. **Automatic Deployment**: GitHub Actions handles CI/CD
5. **Monitoring**: Verify deployment through CloudWatch and ALB health checks


## Customization Guidelines and Constraints

### What You Can Modify
- **Application Code**: Complete freedom within Flask framework
- **Dependencies**: Add any Python packages to requirements.txt
- **Database Schema**: Design your PostgreSQL schema as needed
- **Static Assets**: Add CSS, JavaScript, images in appropriate directories
- **API Endpoints**: Implement any REST API or web interface
- **Business Logic**: Implement your specific application requirements

### What You Cannot Modify
- **Project Structure**: Core directory layout is fixed
- **Port Configuration**: Must use port 8000
- **Infrastructure Modules**: Cannot modify Terraform module sources
- **AWS Tags**: University-required tags are mandatory
- **Deployment Roles**: IAM roles and permissions are predefined
- **Domain Structure**: URL patterns follow university standards
- **Authentication Flow**: Cognito + Okta integration is required

### Required Customizations for New Projects
1. **App Code**: Choose unique 4-character identifier
2. **App Name**: Full descriptive name for the application
3. **Repository Name**: GitHub repository name (kebab-case)
4. **Domain Prefix**: URL-friendly name for the application
5. **Okta Credentials**: Obtain new client ID/secret for your app
6. **Vault Configuration**: Set up secrets in appropriate Vault paths

### Infrastructure Customization Options
- **Database Capacity**: Adjust min/max ACU for different environments
- **Container Resources**: Modify CPU/memory allocation in ECS
- **Environment Variables**: Add application-specific configuration
- **Security Groups**: Additional rules for external service access
- **CloudWatch Alarms**: Custom monitoring and alerting rules


### Compliance and Governance Requirements

#### University Standards
- **Cost Center**: All resources tagged with "65351"
- **Support Level**: "Silver USYD" support tier
- **Security Classification**: "HCF" (High Confidentiality Framework)
- **System Priority**: P3 (standard business application)
- **Backup Policy**: Yearly retention for compliance
- **App Owner**: ICT Specialist Academic Services team

#### Change Management
- **Automated Changes**: GitHub Actions creates/closes change requests
- **Approval Process**: Built into deployment pipeline
- **Rollback Capability**: Terraform state management enables rollbacks
- **Documentation**: All changes tracked in GitHub and change management system

#### Security Compliance
- **Vulnerability Scanning**: Mandatory Snyk scanning for containers and infrastructure
- **Access Control**: IAM roles with permissions boundaries
- **Data Encryption**: At rest and in transit encryption required
- **Network Security**: VPC isolation and security group restrictions
- **Authentication**: University SSO through Okta integration

## Recommendations for New Application Development

### Getting Started Checklist
1. **Request App Code**: Coordinate with ICT for unique 4-character identifier
2. **Set Up Repository**: Clone template and update all configuration files
3. **Configure Secrets**: Set up Okta credentials and Vault access
4. **Update Terraform**: Modify locals.tf with your application details
5. **Test Locally**: Ensure Docker Compose setup works correctly
6. **Deploy to Dev**: Push to release/dev branch for first deployment

### Development Best Practices
- **Start Simple**: Begin with the Hello World template and add features incrementally
- **Database First**: Design your PostgreSQL schema early in development
- **Environment Parity**: Keep dev/test/prod environments as similar as possible
- **Monitoring**: Implement comprehensive logging and health checks from the start
- **Security**: Never hardcode secrets; always use environment variables or Secrets Manager

### Common Pitfalls to Avoid
- **Port Conflicts**: Don't change the port from 8000
- **Host Binding**: Always bind to 0.0.0.0, not localhost
- **Database Connections**: Handle connection failures gracefully for Aurora Serverless
- **Authentication**: Don't bypass Cognito authentication in production
- **Resource Naming**: Follow the exact naming conventions to avoid deployment failures

### Support and Resources
- **ICT Team**: ict.specialistacademicservices@sydney.edu.au
- **Documentation**: Terraform modules repository has detailed documentation
- **Shared Workflows**: GitHub workflows repository provides reusable CI/CD components
- **Vault Access**: Required for secrets management and deployment credentials

This framework provides a robust, secure, and scalable foundation for developing Flask applications within the University of Sydney ICT environment. While it imposes certain constraints, it ensures consistency, security, and maintainability across all applications in the ecosystem.

