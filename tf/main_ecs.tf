module "ecs_fargate" {
  depends_on = [module.cloudwatch_log_group]
  source     = "git@github.com:sydney-uni-ict/terraform-modules.git//modules/aws/ecs-fargate?ref=v1.7.19"

  prefix         = local.resource_prefix
  app_code       = local.app_code
  otel_collector = true

  containers = [
    {
      name            = local.container_name
      registry_image  = var.registry_image
      container_ports = [local.container_port]
      environment = [
        {
          name  = "DB_NAME"
          value = module.rds_aurora_cluster.database_name
        },
        {
          name  = "DB_HOST"
          value = module.rds_aurora_cluster.endpoint
        },
        {
          name  = "DB_PORT"
          value = module.rds_aurora_cluster.port
        },
      ]
      secrets = [
        {
          name      = "DB_USER"
          valueFrom = "${module.rds_aurora_cluster.master_secret_arn}:username::"
        },
        {
          name      = "DB_PASS"
          valueFrom = "${module.rds_aurora_cluster.master_secret_arn}:password::"
        },
      ]
    }
  ]

  cloudwatch_log_group_name = module.cloudwatch_log_group.name

  execution_role_grants = {
    ecr_repository_arns = [
      "arn:aws:ecr:${local.aws_region}:${module.constants.aws_account_id.tooling}:repository/${local.app_code}",
    ]
    cloudwatch_log_arns = [
      module.cloudwatch_log_group.arn,
      "${module.cloudwatch_log_group.arn}:log-stream:*",
    ]
    secrets_manager_arns = [
      module.rds_aurora_cluster.master_secret_arn,
    ]
    kms_key_arns = [
      module.rds_aurora_cluster.key_arn,
    ]
  }

  alb_target_groups = [{
    container_name = local.container_name
    container_port = local.container_port
    domain_prefix  = local.domain_prefix
    cognito = {
      user_pool_arn       = module.cognito.user_pool_arn
      user_pool_client_id = module.cognito.user_pool_client_id
      user_pool_domain    = module.cognito.cognito_domain_name
    }
  }]

  security_group_rules = {
    all_https                     = true
    postgresql_security_group_ids = [module.rds_aurora_cluster.security_group_id]
  }
}
