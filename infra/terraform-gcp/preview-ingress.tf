variable "preview_client_cidr" {
  description = "Optional IPv4 /32 permitted to access the isolated preview over HTTPS."
  type        = string
  default     = null

  validation {
    condition     = var.preview_client_cidr == null ? true : can(cidrnetmask(var.preview_client_cidr)) && endswith(var.preview_client_cidr, "/32")
    error_message = "Set a single IPv4 /32 or leave this unset."
  }
}

resource "google_compute_firewall" "preview_acme" {
  count         = var.preview_client_cidr == null ? 0 : 1
  name          = "${local.name}-preview-acme"
  network       = google_compute_network.migration.id
  direction     = "INGRESS"
  source_ranges = ["0.0.0.0/0"]
  target_tags   = [local.name]

  allow {
    protocol = "tcp"
    ports    = ["80"]
  }
}

resource "google_compute_firewall" "preview_https" {
  count         = var.preview_client_cidr == null ? 0 : 1
  name          = "${local.name}-preview-https"
  network       = google_compute_network.migration.id
  direction     = "INGRESS"
  source_ranges = [var.preview_client_cidr]
  target_tags   = [local.name]

  allow {
    protocol = "tcp"
    ports    = ["443"]
  }
}
