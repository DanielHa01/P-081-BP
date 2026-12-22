locals {
  docker_hub_image_pattern = "^docker[.]io/[a-z0-9][a-z0-9_-]*/[a-z0-9]+([._-][a-z0-9]+)*@sha256:[0-9a-f]{64}$"
}

resource "aws_ssm_document" "deploy" {
  name            = "GSM08-Pilot-Deploy"
  document_type   = "Command"
  document_format = "JSON"
  target_type     = "/AWS::EC2::Instance"

  content = jsonencode({
    schemaVersion = "2.2"
    description   = "Pull pinned Docker Hub images and deploy the GSM-08 pilot."
    parameters = {
      BackendImage = {
        type           = "String"
        allowedPattern = local.docker_hub_image_pattern
      }
      WebImage = {
        type           = "String"
        allowedPattern = local.docker_hub_image_pattern
      }
      VoiceEnabled = {
        type          = "String"
        default       = "false"
        allowedValues = ["true", "false"]
      }
    }
    mainSteps = [{
      action = "aws:runShellScript"
      name   = "deploy"
      inputs = {
        timeoutSeconds = "900"
        runCommand = concat([
          "set -eu",
          "script=$(mktemp /tmp/gsm08-deploy.XXXXXX)",
          "trap 'rm -f -- \"$script\"' EXIT",
          "cat > \"$script\" <<'GSM08_DEPLOY_SCRIPT'",
          ], split("\n", replace(trimspace(file("${path.module}/deploy-on-ec2.sh")), "\r\n", "\n")), [
          "GSM08_DEPLOY_SCRIPT",
          "bash \"$script\" '{{ BackendImage }}' '{{ WebImage }}' '${var.demo_hostname}' '{{ VoiceEnabled }}' </dev/null"
        ])
      }
    }]
  })
}
