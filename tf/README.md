# Overview

* The IaC (Infrastructure as Code/Config) is done using Terraform
* The Terraform config to deploy the application is located in `tf/`
* You can deploy the infrastructure by changing to the relevant directory and running Terraform commands;
  * `terraform init` to download the provider & module dependencies
  * `terraform plan` to show on screen the changes that are to be applied for this project
  * `terraform apply` to apply the changes of this project
  * `terraform destroy` to remove all infrastructure in the project

## Accounts

Since the one project would be used to deploy to multiple accounts, make sure you have the right account selected before running commands.

1. Set the `AWS_PROFILE` environment variable
1. Set the `BUCKET_NAME` environment variable
1. Re-run `terraform init -backend-config="bucket=${BUCKET_NAME}"`

# Initialise local Terraform deployments

Configuring the S3 storage for your Terraform 'provider'
* Terraform will store the state in an S3 bucket
* This is project & environment dependent
* Commands are given below to simplify re-calculating this bucket for the `terraform init` command

```
cd tf
export AWS_PROFILE=dev
APP_PREFIX=darth
AWS_TF_BUCKET_NAME=$(aws s3api list-buckets --prefix ${APP_PREFIX}.tfstate --query 'Buckets[].Name' --output text)
terraform init -backend-config="bucket=${AWS_TF_BUCKET_NAME}"
```

Certain variables are required for deployment. Set them using a local `.tfvars` file - this file should already be in `.gitignore` and not committed to version control.

```
APP_CODE=arrd
OKTA_CLIENT_ID=$(vault kv get -field=data -format=json kv/dad/${APP_CODE}/dev/okta | jq -r '.client_id')
OKTA_CLIENT_SECRET=$(vault kv get -field=data -format=json kv/dad/${APP_CODE}/dev/okta | jq -r '.client_secret')
cat <<EOF>terraform.tfvars
okta_client_id = "$OKTA_CLIENT_ID"
okta_client_secret = "$OKTA_CLIENT_SECRET"
registry_image = "-"
EOF
```

# Deployment

# 1. Check planned changes

```
export AWS_PROFILE=dev
cd tf
terraform plan
```

# 2. Apply changes

```
export AWS_PROFILE=dev
cd tf
terraform apply
```
