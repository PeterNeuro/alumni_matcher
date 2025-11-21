module "terraform_modules_version" {
  source = "git@github.com:sydney-uni-ict/terraform-modules.git//modules/misc/modules-version?ref=v1.7.19"
}

module "constants" {
  source = "git@github.com:sydney-uni-ict/terraform-modules.git//modules/misc/constants?ref=v1.7.19"
}

module "cloudwatch_log_group" {
  source   = "git@github.com:sydney-uni-ict/terraform-modules.git//modules/aws/cloudwatch-log-group?ref=v1.7.19"
  prefix   = local.resource_prefix
  app_code = local.app_code
}

module "rds_aurora_cluster" {
  source       = "git@github.com:sydney-uni-ict/terraform-modules.git//modules/aws/rds-aurora-cluster?ref=v1.7.19"
  prefix       = local.resource_prefix
  app_code     = local.app_code
  cluster_type = "postgres"
  capacity = {
    max = local.rds_capacity.max
    min = local.rds_capacity.min
  }
}

module "cognito" {
  source                = "git@github.com:sydney-uni-ict/terraform-modules.git//modules/aws/cognito?ref=v1.7.19"
  prefix                = local.resource_prefix
  app_code              = local.app_code
  cognito_domain_prefix = local.fqdn
  okta = {
    oidc = {
      client_id     = var.okta_client_id
      client_secret = var.okta_client_secret
    }
    preview       = local.okta_preview
    callback_urls = local.cognito_callback_urls
  }
}

module "rds_secret_sync" {
  depends_on                = [module.cloudwatch_log_group]
  source                    = "git@github.com:sydney-uni-ict/terraform-modules.git//modules/aws/secrets-monitor?ref=v1.7.19"
  prefix                    = local.resource_prefix
  app_code                  = local.app_code
  cloudwatch_log_group_name = module.cloudwatch_log_group.name
  source_arn                = module.rds_aurora_cluster.master_secret_arn
  vault_destination_path    = "kv/data/dad/${local.app_code}/${local.aws_account_alias}/rds"
  ecs_service = {
    cluster_arn  = module.ecs_fargate.cluster_arn
    service_name = module.ecs_fargate.service_name
  }
}
