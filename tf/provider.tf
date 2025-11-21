provider "aws" {
  region = local.aws_region
  default_tags {
    tags = {
      "uni:billing:support"           = "silver usyd"
      "uni:operations:backup"         = "yearly"
      "uni:operations:role"           = "app"
      "uni:operations:systempriority" = "p3"
      "uni:billing:costcentre"        = "65351"
      "uni:operations:security"       = "hcf"
      "uni:billing:program"           = "psu"
      "uni:operations:appowner"       = "ict.specialistacademicservices@sydney.edu.au"
      "uni:billing:application"       = local.app_code
      "uni:billing:appname"           = local.app_name
      "uni:operations:reponame"       = local.repo_name
      "ICT_TERRAFORM_MODULES_VERSION" = module.terraform_modules_version.version
    }
  }

  dynamic "assume_role" {
    for_each = (var.assume_deployment_role == true ? [1] : [])
    content {
      role_arn = local.deployment_role_arn
    }
  }
}

terraform {
  backend "s3" {
    key          = "terraform.tfstate"
    region       = "ap-southeast-2"
    use_lockfile = true
  }
}
