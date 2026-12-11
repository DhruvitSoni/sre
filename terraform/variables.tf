variable "project" {
  type    = string
  default = "sre-platform"
}

variable "environment" {
  type    = string
  default = "dev"
}

variable "region" {
  type    = string
  default = "ca-central-1"
}

variable "vpc_cidr" {
  type    = string
  default = "10.20.0.0/16"
}

variable "cluster_version" {
  type    = string
  default = "1.31"
}

variable "node_instance_types" {
  description = "Spot-friendly instance types for the worker node group"
  type        = list(string)
  default     = ["t3.medium", "t3a.medium"]
}

variable "github_repo" {
  description = "GitHub repo allowed to deploy, as owner/name"
  type        = string
  default     = "YOUR_USER/sre-platform"
}
