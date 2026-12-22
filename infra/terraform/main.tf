locals {
  name = "gsm08-pilot"
  cloud_init = templatefile("${path.module}/cloud-init.yaml.tftpl", {
    hostname = var.demo_hostname
  })
}

data "aws_partition" "current" {}

data "aws_subnet" "public" {
  id = var.public_subnet_id
}

data "aws_ami" "ubuntu" {
  owners      = ["099720109477"]
  most_recent = true

  filter {
    name   = "name"
    values = ["ubuntu/images/hvm-ssd-gp3/ubuntu-noble-24.04-amd64-server-*"]
  }
}

resource "aws_security_group" "web" {
  name        = local.name
  description = "Public Caddy HTTP and HTTPS ingress"
  vpc_id      = data.aws_subnet.public.vpc_id

  ingress {
    description = "HTTP redirect and ACME"
    protocol    = "tcp"
    from_port   = 80
    to_port     = 80
    cidr_blocks = ["0.0.0.0/0"]
  }

  ingress {
    description = "HTTPS and WebSocket"
    protocol    = "tcp"
    from_port   = 443
    to_port     = 443
    cidr_blocks = ["0.0.0.0/0"]
  }

  egress {
    protocol    = "-1"
    from_port   = 0
    to_port     = 0
    cidr_blocks = ["0.0.0.0/0"]
  }
}

resource "aws_iam_role" "pilot" {
  name = local.name
  assume_role_policy = jsonencode({
    Version = "2012-10-17"
    Statement = [{
      Effect    = "Allow"
      Action    = "sts:AssumeRole"
      Principal = { Service = "ec2.amazonaws.com" }
    }]
  })
}

resource "aws_iam_role_policy_attachment" "ssm" {
  role       = aws_iam_role.pilot.name
  policy_arn = "arn:${data.aws_partition.current.partition}:iam::aws:policy/AmazonSSMManagedInstanceCore"
}

resource "aws_iam_instance_profile" "pilot" {
  name = local.name
  role = aws_iam_role.pilot.name
}

resource "aws_instance" "pilot" {
  ami                         = data.aws_ami.ubuntu.id
  instance_type               = var.instance_type
  subnet_id                   = data.aws_subnet.public.id
  associate_public_ip_address = true
  vpc_security_group_ids      = [aws_security_group.web.id]
  iam_instance_profile        = aws_iam_instance_profile.pilot.name
  user_data_base64            = base64gzip(local.cloud_init)

  root_block_device {
    encrypted   = true
    volume_type = "gp3"
    volume_size = var.root_volume_size_gib
  }

  metadata_options {
    http_endpoint               = "enabled"
    http_tokens                 = "required"
    http_put_response_hop_limit = var.enable_google_wif ? 2 : 1
  }

  lifecycle {
    # Avoid replacing the stateful pilot whenever Canonical publishes an AMI.
    ignore_changes = [ami]
  }

  tags       = { Name = local.name }
  depends_on = [aws_iam_role_policy_attachment.ssm]
}

resource "aws_eip" "pilot" {
  domain   = "vpc"
  instance = aws_instance.pilot.id
  tags     = { Name = local.name }
}
