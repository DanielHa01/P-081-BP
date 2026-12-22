variable "production_public_ingress" {
  description = "Enable public HTTP and HTTPS during the approved production cutover."
  type        = bool
  default     = false
}

resource "google_compute_firewall" "production_web" {
  count         = var.production_public_ingress ? 1 : 0
  name          = "${local.name}-public-web"
  network       = google_compute_network.migration.id
  direction     = "INGRESS"
  source_ranges = ["0.0.0.0/0"]
  target_tags   = [local.name]

  allow {
    protocol = "tcp"
    ports    = ["80", "443"]
  }
}

variable "production_native_media_ingress" {
  description = "After approval, open Native LiveKit RTC and TURN UDP on the production VM. TURN TLS shares the existing TCP 443 ingress."
  type        = bool
  default     = false
}

variable "production_native_rtc_tcp_ingress" {
  description = "After approval, allow the optional Native LiveKit direct RTC TCP fallback."
  type        = bool
  default     = false
}

resource "google_compute_firewall" "production_native_udp" {
  count         = var.production_public_ingress && var.production_native_media_ingress ? 1 : 0
  name          = "${local.name}-native-media-udp"
  network       = google_compute_network.migration.id
  direction     = "INGRESS"
  source_ranges = ["0.0.0.0/0"]
  target_tags   = [local.name]

  allow {
    protocol = "udp"
    ports    = ["3478", "7882"]
  }
}

resource "google_compute_firewall" "production_native_rtc_tcp" {
  count         = var.production_public_ingress && var.production_native_media_ingress && var.production_native_rtc_tcp_ingress ? 1 : 0
  name          = "${local.name}-native-rtc-tcp"
  network       = google_compute_network.migration.id
  direction     = "INGRESS"
  source_ranges = ["0.0.0.0/0"]
  target_tags   = [local.name]

  allow {
    protocol = "tcp"
    ports    = ["7881"]
  }
}
