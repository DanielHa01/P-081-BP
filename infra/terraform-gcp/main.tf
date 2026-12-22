terraform {
  required_version = ">= 1.9, < 2.0"
  required_providers {
    google = {
      source  = "hashicorp/google"
      version = "~> 7.0"
    }
  }
}

provider "google" {
  project = "gsm-08"
  region  = "asia-southeast1"
  zone    = "asia-southeast1-a"
}

locals {
  name   = "gsm08-production-migration"
  region = "asia-southeast1"
  zone   = "asia-southeast1-a"
}

resource "google_compute_network" "migration" {
  name                    = local.name
  auto_create_subnetworks = false
}

resource "google_compute_subnetwork" "migration" {
  name                     = local.name
  region                   = local.region
  network                  = google_compute_network.migration.id
  ip_cidr_range            = "10.68.80.0/24"
  private_ip_google_access = true
}

resource "google_compute_firewall" "iap" {
  name          = "${local.name}-iap"
  network       = google_compute_network.migration.id
  direction     = "INGRESS"
  source_ranges = ["35.235.240.0/20"]
  target_tags   = [local.name]

  allow {
    protocol = "tcp"
    ports    = ["22"]
  }
}

variable "rehearsal_transfer_source_cidr" {
  description = "Optional single IPv4 source for a short-lived, sealed migration transfer."
  type        = string
  default     = null

  validation {
    condition     = var.rehearsal_transfer_source_cidr == null ? true : can(cidrnetmask(var.rehearsal_transfer_source_cidr)) && endswith(var.rehearsal_transfer_source_cidr, "/32")
    error_message = "Set a single IPv4 /32 or leave this unset."
  }
}

resource "google_compute_firewall" "transfer" {
  count         = var.rehearsal_transfer_source_cidr == null ? 0 : 1
  name          = "${local.name}-transfer"
  network       = google_compute_network.migration.id
  direction     = "INGRESS"
  source_ranges = [var.rehearsal_transfer_source_cidr]
  target_tags   = [local.name]

  allow {
    protocol = "tcp"
    ports    = ["8443"]
  }
}

variable "rehearsal_operator_cidr" {
  description = "Optional single IPv4 source for temporary OS Login access when IAP is unavailable."
  type        = string
  default     = null

  validation {
    condition     = var.rehearsal_operator_cidr == null ? true : can(cidrnetmask(var.rehearsal_operator_cidr)) && endswith(var.rehearsal_operator_cidr, "/32")
    error_message = "Set a single IPv4 /32 or leave this unset."
  }
}

resource "google_compute_firewall" "operator" {
  count         = var.rehearsal_operator_cidr == null ? 0 : 1
  name          = "${local.name}-operator"
  network       = google_compute_network.migration.id
  direction     = "INGRESS"
  source_ranges = [var.rehearsal_operator_cidr]
  target_tags   = [local.name]

  allow {
    protocol = "tcp"
    ports    = ["22"]
  }
}

resource "google_compute_address" "migration" {
  name   = local.name
  region = local.region
}

resource "google_service_account" "migration" {
  account_id   = "gsm08-prod-migration"
  display_name = "GSM-08 production migration VM"
}

resource "google_project_iam_member" "runtime" {
  for_each = toset([
    "roles/cloudtrace.agent",
    "roles/logging.logWriter",
    "roles/monitoring.metricWriter",
    "roles/serviceusage.serviceUsageConsumer",
    "roles/speech.client",
  ])
  project = "gsm-08"
  role    = each.value
  member  = google_service_account.migration.member
}

resource "google_compute_resource_policy" "daily_backup" {
  name   = "${local.name}-daily"
  region = local.region

  snapshot_schedule_policy {
    schedule {
      daily_schedule {
        days_in_cycle = 1
        start_time    = "20:00"
      }
    }

    retention_policy {
      max_retention_days    = 7
      on_source_disk_delete = "KEEP_AUTO_SNAPSHOTS"
    }

    snapshot_properties {
      storage_locations = [local.region]
    }
  }
}

resource "google_compute_instance" "migration" {
  name                = local.name
  machine_type        = "e2-standard-8"
  zone                = local.zone
  tags                = [local.name]
  deletion_protection = true
  labels              = { purpose = "production-migration" }

  boot_disk {
    auto_delete = false
    initialize_params {
      image = "ubuntu-os-cloud/ubuntu-2404-lts-amd64"
      type  = "pd-balanced"
      size  = 50
    }
  }

  scheduling {
    provisioning_model = "STANDARD"
    automatic_restart  = true
  }

  shielded_instance_config {
    enable_secure_boot          = true
    enable_vtpm                 = true
    enable_integrity_monitoring = true
  }

  metadata = {
    enable-oslogin         = "TRUE"
    block-project-ssh-keys = "TRUE"
    serial-port-enable     = "FALSE"
    startup-script         = file("${path.module}/bootstrap.sh")
  }

  network_interface {
    subnetwork = google_compute_subnetwork.migration.id
    access_config {
      nat_ip = google_compute_address.migration.address
    }
  }

  service_account {
    email  = google_service_account.migration.email
    scopes = ["cloud-platform"]
  }

  depends_on = [google_project_iam_member.runtime]
}

resource "google_compute_disk_resource_policy_attachment" "daily_backup" {
  name = google_compute_resource_policy.daily_backup.name
  disk = basename(google_compute_instance.migration.boot_disk[0].source)
  zone = local.zone
}

output "instance_name" {
  value = google_compute_instance.migration.name
}

output "external_ip" {
  value = google_compute_address.migration.address
}
