variable "target_account" {
  description = "The target AWS account for Terraform actions"
  type        = string
  default     = null
}

variable "target_region" {
  description = "The target AWS region for Terraform actions"
  type        = string
  default     = null
}

variable "assume_deployment_role" {
  description = "Whether the deployment role should be assumed for Terraform activities"
  type        = bool
  default     = true
}

variable "registry_image" {
  description = "ECR registry image to use for the ECS container"
  type        = string
}

variable "okta_client_id" {
  description = "Okta OIDC client ID"
  type        = string
  sensitive   = true
}

variable "okta_client_secret" {
  description = "Okta OIDC client secret"
  type        = string
  sensitive   = true
}
