terraform {
  required_providers {
    aws = {
      source  = "hashicorp/aws"
      version = "5.97.0"
    }
    external = {
      source  = "hashicorp/external"
      version = "2.3.5"
    }
    local = {
      source  = "hashicorp/local"
      version = "2.5.2"
    }
  }
}
