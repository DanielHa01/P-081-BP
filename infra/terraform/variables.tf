variable "aws_region" {
  type        = string
  description = "AWS region containing the selected public subnet."
}

variable "aws_account_id" {
  type        = string
  description = "Expected AWS account ID. The provider refuses other accounts."

  validation {
    condition     = can(regex("^[0-9]{12}$", var.aws_account_id))
    error_message = "Enter a 12-digit AWS account ID."
  }
}

variable "public_subnet_id" {
  type        = string
  description = "Existing subnet with an IPv4 route to an Internet Gateway."
}

variable "demo_hostname" {
  type        = string
  description = "Public DNS hostname for Caddy HTTPS."

  validation {
    condition = (
      length(var.demo_hostname) <= 253 &&
      can(regex("^([a-z0-9]([a-z0-9-]{0,61}[a-z0-9])?\\.)+[a-z][a-z0-9-]{0,61}[a-z0-9]$", var.demo_hostname))
    )
    error_message = "Enter a lowercase public DNS hostname without a scheme, port or path."
  }
}

variable "instance_type" {
  type        = string
  description = "x86_64 EC2 instance type for the pilot."
  default     = "t3.medium"
}

variable "enable_google_wif" {
  type        = bool
  description = "Allow IMDSv2 responses to reach the API container for Google AWS workload federation."
  default     = false
}

variable "root_volume_size_gib" {
  type        = number
  description = "Size of the encrypted gp3 volume holding the app and Docker data."
  default     = 30

  validation {
    condition     = var.root_volume_size_gib >= 20 && floor(var.root_volume_size_gib) == var.root_volume_size_gib
    error_message = "Use at least 20 GiB in whole GiB."
  }
}
