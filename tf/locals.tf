locals {
  aws_account_id      = coalesce(var.target_account, data.external.aws_caller_identity.result.Account)
  aws_region          = coalesce(var.target_region, module.constants.aws_region.sydney)
  aws_account_alias   = module.constants.aws_account_alias[local.aws_account_id]
  app_code            = "arrd"
  app_name            = "AI Research Translation Hub: ROI Drafter"
  repo_name           = "roi-drafter"
  domain_prefix       = "roi-drafter"
  deployment_role_arn = "arn:aws:iam::${local.aws_account_id}:role/usyd-${local.app_code}-tf"

  env_prefix                      = module.constants.aws_environment_prefix[local.aws_account_id]
  resource_prefix                 = upper("${local.env_prefix}${local.app_code}")
  cloudwatch_log_group_name       = "/${local.app_code}/${local.resource_prefix}"
  permissions_boundary_policy_arn = "arn:aws:iam::${local.aws_account_id}:policy/usyd-${local.app_code}-tf"
  okta_preview                    = local.aws_account_id != module.constants.aws_account_id.prod

  fqdn                  = "${local.domain_prefix}.${module.constants.aws_domain_suffix[local.aws_account_id]}"
  cognito_callback_urls = ["https://${local.fqdn}/oauth2/idpresponse"]
  container_name        = "main"
  container_port        = 8000

  rds_capacity = {
    "${module.constants.aws_account_id.dev}" = {
      max = 1.0
      min = 0.0
    }
    "${module.constants.aws_account_id.test}" = {
      max = 1.0
      min = 0.0
    }
    "${module.constants.aws_account_id.prod}" = {
      max = 1.0
      min = 1.0
    }
  }[local.aws_account_id]
}
