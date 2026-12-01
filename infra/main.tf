# IaC: genera la configuracion local del servicio a partir de variables versionadas.
# Validacion: tofu fmt -check && tofu init && tofu validate && tofu plan
terraform {
  required_version = ">= 1.6.0"
  required_providers {
    local = {
      source  = "hashicorp/local"
      version = "~> 2.5"
    }
  }
}

variable "umbral_c" {
  description = "La alerta se activa solo si la temperatura supera este valor."
  type        = number
  default     = 30

  validation {
    condition     = var.umbral_c > 0 && var.umbral_c < 60
    error_message = "El umbral debe estar entre 0 y 60 grados."
  }
}

variable "zona_horaria" {
  description = "Zona horaria de la sede."
  type        = string
  default     = "America/Lima"
}

resource "local_file" "configuracion" {
  filename        = "${path.module}/generado/servicio.env"
  file_permission = "0644"
  content         = <<-EOT
    UMBRAL_TEMPERATURA_C=${var.umbral_c}
    ZONA_HORARIA=${var.zona_horaria}
  EOT
}

output "archivo_configuracion" {
  value = local_file.configuracion.filename
}
