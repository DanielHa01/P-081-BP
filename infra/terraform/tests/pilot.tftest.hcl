mock_provider "aws" {
  mock_data "aws_partition" {
    defaults = {
      partition = "aws"
    }
  }

  mock_data "aws_subnet" {
    defaults = {
      vpc_id = "vpc-1234567890abcdef0"
    }
  }
}

run "voice_wif_plan" {
  command = plan

  variables {
    enable_google_wif = true
  }

  assert {
    condition = (
      aws_instance.pilot.metadata_options[0].http_tokens == "required" &&
      aws_instance.pilot.metadata_options[0].http_put_response_hop_limit == 2
    )
    error_message = "Voice federation requires IMDSv2 tokens to reach the API container."
  }
}

variables {
  aws_region       = "ap-southeast-1"
  aws_account_id   = "123456789012"
  public_subnet_id = "subnet-1234567890abcdef0"
  demo_hostname    = "demo.example.com"
}

run "pilot_plan" {
  command = plan

  variables {
    enable_google_wif = false
  }

  assert {
    condition = toset([
      for rule in aws_security_group.web.ingress :
      "${rule.protocol}:${rule.from_port}:${rule.to_port}"
    ]) == toset(["tcp:80:80", "tcp:443:443"])
    error_message = "Caddy HTTP and HTTPS must be the only inbound ports."
  }

  assert {
    condition = (
      aws_instance.pilot.metadata_options[0].http_tokens == "required" &&
      aws_instance.pilot.metadata_options[0].http_put_response_hop_limit == 1 &&
      aws_instance.pilot.root_block_device[0].encrypted
    )
    error_message = "The instance must require IMDSv2 and encrypt the root disk."
  }

  assert {
    condition = (
      aws_instance.pilot.instance_type == "t3.medium" &&
      strcontains(local.cloud_init, "demo.example.com") &&
      strcontains(local.cloud_init, "reverse_proxy 127.0.0.1:8000") &&
      strcontains(local.cloud_init, "docker-compose-v2")
    )
    error_message = "The pilot must bootstrap Compose and same-origin Caddy proxying."
  }

  assert {
    condition = (
      length(jsondecode(aws_ssm_document.deploy.content).mainSteps) == 1 &&
      jsondecode(aws_ssm_document.deploy.content).mainSteps[0].action == "aws:runShellScript" &&
      can(regex(local.docker_hub_image_pattern, "docker.io/team/gsm08@sha256:${join("", [for i in range(64) : "a"])}")) &&
      !can(regex(local.docker_hub_image_pattern, "docker.io/team/gsm08:latest"))
    )
    error_message = "SSM must accept pinned Docker Hub images and run the deployment directly."
  }

  assert {
    condition = (
      !strcontains(aws_ssm_document.deploy.content, "bash -s --") &&
      strcontains(aws_ssm_document.deploy.content, "--interactive=false")
    )
    error_message = "Compose must not be able to consume the remainder of the SSM deployment script from stdin."
  }
}
