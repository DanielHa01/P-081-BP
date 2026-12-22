output "instance_id" {
  value = aws_instance.pilot.id
}

output "public_ip" {
  value = aws_eip.pilot.public_ip
}

output "origin" {
  value = "https://${var.demo_hostname}"
}

output "session_command" {
  value = "aws ssm start-session --region ${var.aws_region} --target ${aws_instance.pilot.id}"
}

output "deploy_document" {
  value = aws_ssm_document.deploy.name
}

output "aws_region" {
  value = var.aws_region
}
