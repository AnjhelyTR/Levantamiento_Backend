"""Esquemas de autenticacion (HUE01 estudiante / HUD01 docente)."""

from datetime import date

from pydantic import BaseModel, Field


class EstudianteRegistro(BaseModel):
    dni: str = Field(min_length=1, max_length=15)
    nombres: str = Field(min_length=1, max_length=100)
    apellidos: str = Field(min_length=1, max_length=100)
    fecha_nacimiento: date | None = None
    clave: str = Field(min_length=1, max_length=32)
    id_grado: int


class EstudianteLogin(BaseModel):
    dni: str = Field(min_length=1, max_length=15)
    clave: str = Field(min_length=1, max_length=32)


class DocenteRegistro(BaseModel):
    nombres: str = Field(min_length=1, max_length=100)
    apellidos: str = Field(min_length=1, max_length=100)
    correo: str = Field(min_length=1, max_length=150)
    contrasena: str = Field(min_length=1, max_length=64)
    id_institucion: int | None = None


class DocenteLogin(BaseModel):
    correo: str = Field(min_length=1, max_length=150)
    contrasena: str = Field(min_length=1, max_length=64)


class AuthOut(BaseModel):
    """Respuesta de registro/login: token Bearer y datos minimos del usuario."""

    token: str
    rol: str  # 'estudiante' | 'docente'
    id_usuario: int
    nombres: str
    apellidos: str
    dni: str | None = None
    correo: str | None = None
