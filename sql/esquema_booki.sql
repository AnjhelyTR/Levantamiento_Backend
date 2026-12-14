-- ============================================================
-- Booki - esquema de 16 tablas en singular + tabla tecnica `sesion`
--
-- PROPUESTA: las tablas y columnas son las de CLAUDE.md (seccion 3). Los
-- tipos, longitudes, valores por defecto y nulabilidad NO estan definidos en
-- las reglas del proyecto y aqui son una propuesta; si ya existe un script
-- del diagrama original (DBeaver), ese script manda y este se ajusta a el.
--
-- No se ejecuta solo: el backend no crea ni altera tablas.
-- Literales: estado 'AC' / 'IN'; estado_descarga y terminado 'SI' / 'NO'.
-- Sin ON DELETE CASCADE a proposito: el historial nunca se borra en cadena.
-- ============================================================

CREATE DATABASE IF NOT EXISTS booki
  CHARACTER SET utf8mb4 COLLATE utf8mb4_unicode_ci;
USE booki;

CREATE TABLE IF NOT EXISTS distrito (
    id_distrito INT AUTO_INCREMENT PRIMARY KEY,
    nombre      VARCHAR(100) NOT NULL,
    estado      CHAR(2)      NOT NULL DEFAULT 'AC'
) ENGINE=InnoDB;

CREATE TABLE IF NOT EXISTS institucion_educativa (
    id_institucion INT AUTO_INCREMENT PRIMARY KEY,
    numero         VARCHAR(20)  NULL,
    nombre         VARCHAR(150) NOT NULL,
    direccion      VARCHAR(200) NULL,
    estado         CHAR(2)      NOT NULL DEFAULT 'AC',
    id_distrito    INT          NOT NULL,
    CONSTRAINT fk_institucion_distrito
        FOREIGN KEY (id_distrito) REFERENCES distrito (id_distrito)
) ENGINE=InnoDB;

CREATE TABLE IF NOT EXISTS grado (
    id_grado INT AUTO_INCREMENT PRIMARY KEY,
    nombres  VARCHAR(50) NOT NULL,
    nivel    VARCHAR(30) NOT NULL,
    estado   CHAR(2)     NOT NULL DEFAULT 'AC'
) ENGINE=InnoDB;

CREATE TABLE IF NOT EXISTS docente (
    id_docente     INT AUTO_INCREMENT PRIMARY KEY,
    nombres        VARCHAR(100) NOT NULL,
    apellidos      VARCHAR(100) NOT NULL,
    correo         VARCHAR(150) NOT NULL UNIQUE,
    contrasena     VARCHAR(255) NOT NULL,
    estado         CHAR(2)      NOT NULL DEFAULT 'AC',
    id_institucion INT          NULL,
    CONSTRAINT fk_docente_institucion
        FOREIGN KEY (id_institucion) REFERENCES institucion_educativa (id_institucion)
) ENGINE=InnoDB;

CREATE TABLE IF NOT EXISTS estudiante (
    id_estudiante    INT AUTO_INCREMENT PRIMARY KEY,
    dni              CHAR(8)      NOT NULL UNIQUE,
    nombres          VARCHAR(100) NOT NULL,
    apellidos        VARCHAR(100) NOT NULL,
    fecha_nacimiento DATE         NULL,
    clave            VARCHAR(255) NOT NULL,
    cantidad_copas   INT          NOT NULL DEFAULT 0,
    estado           CHAR(2)      NOT NULL DEFAULT 'AC',
    id_docente       INT          NULL,
    id_grado         INT          NOT NULL,
    CONSTRAINT fk_estudiante_docente
        FOREIGN KEY (id_docente) REFERENCES docente (id_docente),
    CONSTRAINT fk_estudiante_grado
        FOREIGN KEY (id_grado) REFERENCES grado (id_grado)
) ENGINE=InnoDB;

CREATE TABLE IF NOT EXISTS tipo_texto (
    id_tipo_texto INT AUTO_INCREMENT PRIMARY KEY,
    nombres       VARCHAR(100) NOT NULL,
    descripcion   VARCHAR(255) NULL,
    estado        CHAR(2)      NOT NULL DEFAULT 'AC'
) ENGINE=InnoDB;

CREATE TABLE IF NOT EXISTS categoria (
    id_categoria  INT AUTO_INCREMENT PRIMARY KEY,
    nombre        VARCHAR(100) NOT NULL,
    descripcion   VARCHAR(255) NULL,
    estado        CHAR(2)      NOT NULL DEFAULT 'AC',
    id_tipo_texto INT          NOT NULL,
    CONSTRAINT fk_categoria_tipo_texto
        FOREIGN KEY (id_tipo_texto) REFERENCES tipo_texto (id_tipo_texto)
) ENGINE=InnoDB;

CREATE TABLE IF NOT EXISTS autor (
    id_autor  INT AUTO_INCREMENT PRIMARY KEY,
    nombres   VARCHAR(100) NOT NULL,
    apellidos VARCHAR(100) NULL,
    estado    CHAR(2)      NOT NULL DEFAULT 'AC'
) ENGINE=InnoDB;

CREATE TABLE IF NOT EXISTS libro (
    id_libro          INT AUTO_INCREMENT PRIMARY KEY,
    titulo            VARCHAR(150) NOT NULL,
    descripcion       TEXT         NULL,
    edad_recomendada  INT          NOT NULL,
    estado            CHAR(2)      NOT NULL DEFAULT 'AC',
    id_categoria      INT          NOT NULL,
    fecha_publicacion DATE         NULL,
    total_paginas     INT          NOT NULL DEFAULT 1,
    archivo_url       VARCHAR(255) NULL,
    CONSTRAINT fk_libro_categoria
        FOREIGN KEY (id_categoria) REFERENCES categoria (id_categoria)
) ENGINE=InnoDB;

CREATE TABLE IF NOT EXISTS autor_libro (
    id_autor INT     NOT NULL,
    id_libro INT     NOT NULL,
    estado   CHAR(2) NOT NULL DEFAULT 'AC',
    PRIMARY KEY (id_autor, id_libro),
    CONSTRAINT fk_autor_libro_autor FOREIGN KEY (id_autor) REFERENCES autor (id_autor),
    CONSTRAINT fk_autor_libro_libro FOREIGN KEY (id_libro) REFERENCES libro (id_libro)
) ENGINE=InnoDB;

CREATE TABLE IF NOT EXISTS estudiante_libro (
    id_estudiante        INT      NOT NULL,
    id_libro             INT      NOT NULL,
    estado_descarga      CHAR(2)  NOT NULL DEFAULT 'SI',
    fecha_descarga       DATETIME NULL,
    fecha_eliminacion    DATETIME NULL,
    paginas_leidas       INT      NOT NULL DEFAULT 0,
    terminado            CHAR(2)  NOT NULL DEFAULT 'NO',
    fecha_terminado      DATETIME NULL,
    pagina_actual        INT      NOT NULL DEFAULT 1,
    tiempo_lectura       INT      NOT NULL DEFAULT 0,   -- segundos acumulados
    fecha_ultima_lectura DATETIME NULL,
    estado               CHAR(2)  NOT NULL DEFAULT 'AC',
    PRIMARY KEY (id_estudiante, id_libro),
    CONSTRAINT fk_est_libro_estudiante FOREIGN KEY (id_estudiante) REFERENCES estudiante (id_estudiante),
    CONSTRAINT fk_est_libro_libro      FOREIGN KEY (id_libro)      REFERENCES libro (id_libro)
) ENGINE=InnoDB;

CREATE TABLE IF NOT EXISTS cuestionario (
    id_cuestionario INT AUTO_INCREMENT PRIMARY KEY,
    id_estudiante   INT          NOT NULL,
    id_libro        INT          NOT NULL,
    titulo          VARCHAR(150) NOT NULL,
    intentos        INT          NOT NULL DEFAULT 0,
    estado          CHAR(2)      NOT NULL DEFAULT 'AC',
    CONSTRAINT fk_cuestionario_estudiante FOREIGN KEY (id_estudiante) REFERENCES estudiante (id_estudiante),
    CONSTRAINT fk_cuestionario_libro      FOREIGN KEY (id_libro)      REFERENCES libro (id_libro)
) ENGINE=InnoDB;

CREATE TABLE IF NOT EXISTS pregunta (
    id_pregunta     INT AUTO_INCREMENT PRIMARY KEY,
    id_cuestionario INT          NOT NULL,
    enunciado       VARCHAR(255) NOT NULL,
    orden           INT          NOT NULL DEFAULT 1,
    estado          CHAR(2)      NOT NULL DEFAULT 'AC',
    CONSTRAINT fk_pregunta_cuestionario
        FOREIGN KEY (id_cuestionario) REFERENCES cuestionario (id_cuestionario)
) ENGINE=InnoDB;

CREATE TABLE IF NOT EXISTS opcion (
    id_opcion   INT AUTO_INCREMENT PRIMARY KEY,
    id_pregunta INT          NOT NULL,
    texto       VARCHAR(150) NOT NULL,
    es_correcta TINYINT(1)   NOT NULL DEFAULT 0,
    estado      CHAR(2)      NOT NULL DEFAULT 'AC',
    CONSTRAINT fk_opcion_pregunta
        FOREIGN KEY (id_pregunta) REFERENCES pregunta (id_pregunta)
) ENGINE=InnoDB;

CREATE TABLE IF NOT EXISTS juego (
    id_juego    INT AUTO_INCREMENT PRIMARY KEY,
    nombre      VARCHAR(100) NOT NULL,
    costo_copas INT          NOT NULL,
    estado      CHAR(2)      NOT NULL DEFAULT 'AC'
) ENGINE=InnoDB;

CREATE TABLE IF NOT EXISTS estudiante_juego (
    id_estudiante        INT      NOT NULL,
    id_juego             INT      NOT NULL,
    veces_jugadas        INT      NOT NULL DEFAULT 0,
    copas_gastadas       INT      NOT NULL DEFAULT 0,
    fecha_ultima_partida DATETIME NULL,
    estado               CHAR(2)  NOT NULL DEFAULT 'AC',
    PRIMARY KEY (id_estudiante, id_juego),
    CONSTRAINT fk_est_juego_estudiante FOREIGN KEY (id_estudiante) REFERENCES estudiante (id_estudiante),
    CONSTRAINT fk_est_juego_juego      FOREIGN KEY (id_juego)      REFERENCES juego (id_juego)
) ENGINE=InnoDB;

-- ------------------------------------------------------------
-- Tabla tecnica (fuera del diagrama de 16): tokens Bearer.
-- tipo_usuario: 'ES' = estudiante, 'DO' = docente; id_usuario apunta a
-- estudiante.id_estudiante o docente.id_docente segun el tipo.
-- ------------------------------------------------------------
CREATE TABLE IF NOT EXISTS sesion (
    id_sesion    INT AUTO_INCREMENT PRIMARY KEY,
    token        VARCHAR(64) NOT NULL UNIQUE,
    tipo_usuario CHAR(2)     NOT NULL,
    id_usuario   INT         NOT NULL,
    expira_en    DATETIME    NOT NULL,
    creado_en    DATETIME    NOT NULL DEFAULT CURRENT_TIMESTAMP,
    INDEX idx_sesion_usuario (tipo_usuario, id_usuario)
) ENGINE=InnoDB;
