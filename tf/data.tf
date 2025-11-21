data "external" "aws_caller_identity" {
  program = ["aws", "sts", "get-caller-identity"]
}

data "aws_region" "current" {}
