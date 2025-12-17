-- 1. LIMPIEZA INICIAL (Para evitar errores si re-ejecutas el script)
DROP TABLE IF EXISTS detalle_factura CASCADE;
DROP TABLE IF EXISTS facturas CASCADE;
DROP TABLE IF EXISTS resultados_laboratorio CASCADE;
DROP TABLE IF EXISTS historia_clinica CASCADE;
DROP TABLE IF EXISTS admisiones CASCADE;
DROP TABLE IF EXISTS inventario CASCADE;
DROP TABLE IF EXISTS pacientes CASCADE;
DROP TABLE IF EXISTS empresas CASCADE;
DROP TABLE IF EXISTS usuarios CASCADE;

-- ELIMINAR TIPOS PERSONALIZADOS
DROP TYPE IF EXISTS rol_usuario;
DROP TYPE IF EXISTS estado_admision;
DROP TYPE IF EXISTS concepto_aptitud;

-- 2. CREACIÓN DE TIPOS DE DATOS (ENUMS)
-- Esto restringe los valores permitidos, dando integridad a los datos.
CREATE TYPE rol_usuario AS ENUM (
    'admin', 
    'admision', 
    'medico', 
    'laboratorio', 
    'paciente'
);

CREATE TYPE estado_admision AS ENUM (
    'registrado', 
    'en_circuito', 
    'resultados_listos', 
    'cerrado'
);

CREATE TYPE concepto_aptitud AS ENUM (
    'apto', 
    'apto_con_restriccion', 
    'no_apto', 
    'evaluado'
);

-- 3. TABLAS PRINCIPALES

-- Tabla de Usuarios (Para el Login en Streamlit)
CREATE TABLE usuarios (
    id SERIAL PRIMARY KEY,
    nombre_completo VARCHAR(150) NOT NULL,
    email VARCHAR(100) UNIQUE NOT NULL,
    password_hash VARCHAR(255) NOT NULL, -- Aquí guardarás el hash, no la clave plana
    rol rol_usuario NOT NULL,
    creado_en TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
    activo BOOLEAN DEFAULT TRUE
);

-- Tabla de Empresas (Clientes B2B)
CREATE TABLE empresas (
    id SERIAL PRIMARY KEY,
    razon_social VARCHAR(200) NOT NULL,
    ruc VARCHAR(11) UNIQUE NOT NULL,
    direccion VARCHAR(255),
    contacto_email VARCHAR(100)
);

-- Tabla de Pacientes (Trabajadores)
CREATE TABLE pacientes (
    id SERIAL PRIMARY KEY,
    dni VARCHAR(8) UNIQUE NOT NULL,
    nombres VARCHAR(100) NOT NULL,
    apellidos VARCHAR(100) NOT NULL,
    fecha_nacimiento DATE NOT NULL,
    genero VARCHAR(20),
    telefono VARCHAR(20),
    email VARCHAR(100),
    empresa_actual_id INTEGER REFERENCES empresas(id),
    usuario_id INTEGER REFERENCES usuarios(id), -- Los pacientes también pueden ser usuarios
    huella_digital_hash TEXT, -- Simulación para el requisito de biometría
    creado_en TIMESTAMP DEFAULT CURRENT_TIMESTAMP
);

-- Tabla de Inventario (Insumos Médicos)
CREATE TABLE inventario (
    id SERIAL PRIMARY KEY,
    nombre_producto VARCHAR(100) NOT NULL,
    stock_actual INTEGER DEFAULT 0,
    stock_minimo INTEGER DEFAULT 5,
    unidad_medida VARCHAR(20) -- ej: unidad, caja, ml
);

-- 4. TABLAS DEL FLUJO PRINCIPAL (CORE)

-- Tabla de Admisiones (La cita del día)
CREATE TABLE admisiones (
    id SERIAL PRIMARY KEY,
    paciente_id INTEGER REFERENCES pacientes(id) NOT NULL,
    usuario_creador_id INTEGER REFERENCES usuarios(id), -- Quién lo registró en admisión
    fecha_atencion TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
    tipo_examen VARCHAR(50), -- Ej: Pre-ocupacional, Periódico, Retiro
    estado estado_admision DEFAULT 'registrado',
    costo_total DECIMAL(10, 2) DEFAULT 0.00
);

-- Tabla de Historia Clínica (El corazón médico)
-- USO DE JSONB: Permite guardar formularios variables de Streamlit sin alterar la tabla.
CREATE TABLE historia_clinica (
    id SERIAL PRIMARY KEY,
    admision_id INTEGER REFERENCES admisiones(id) UNIQUE NOT NULL,
    medico_id INTEGER REFERENCES usuarios(id),
    
    -- Datos vitales estructurados
    presion_arterial VARCHAR(20),
    temperatura DECIMAL(4,1),
    peso_kg DECIMAL(5,2),
    talla_cm DECIMAL(5,2),
    imc DECIMAL(5,2),
    
    -- Exámenes Flexibles (Triaje, Vista, Audiometría, Musculoesquelético)
    -- Ejemplo de dato: {"ojo_derecho": "20/20", "ojo_izquierdo": "20/30", "observaciones": "..."}
    datos_examen JSONB DEFAULT '{}', 
    
    -- Conclusión final
    conclusion_medica TEXT,
    aptitud concepto_aptitud DEFAULT 'evaluado',
    fecha_cierre TIMESTAMP
);

-- Tabla de Laboratorio
CREATE TABLE resultados_laboratorio (
    id SERIAL PRIMARY KEY,
    admision_id INTEGER REFERENCES admisiones(id),
    tipo_analisis VARCHAR(100), -- Ej: Hemoglobina, Glucosa
    resultado VARCHAR(255),
    archivo_adjunto_url TEXT, -- URL si subes a S3 o ruta local
    usuario_lab_id INTEGER REFERENCES usuarios(id),
    fecha_proceso TIMESTAMP DEFAULT CURRENT_TIMESTAMP
);

-- 5. TABLAS DE FACTURACIÓN

CREATE TABLE facturas (
    id SERIAL PRIMARY KEY,
    admision_id INTEGER REFERENCES admisiones(id),
    numero_serie VARCHAR(20), -- F001-0000123
    monto_total DECIMAL(10, 2) NOT NULL,
    estado_pago VARCHAR(20) DEFAULT 'pendiente', -- pendiente, pagado
    fecha_emision TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
    pdf_url TEXT -- URL del PDF generado por n8n
);

-- 6. DATOS SEMILLA (DUMMY DATA) PARA PROBAR INMEDIATAMENTE
-- Insertar usuarios base
INSERT INTO usuarios (nombre_completo, email, password_hash, rol) VALUES 
('Admin Principal', 'admin@salud.com', 'admin123', 'admin'),
('Dra. Ana Polo', 'medico@salud.com', 'medico123', 'medico'),
('Juan Perez', 'admision@salud.com', 'admision123', 'admision'),
('Lab Tech', 'lab@salud.com', 'lab123', 'laboratorio');

-- Insertar una empresa
INSERT INTO empresas (razon_social, ruc, direccion) VALUES 
('Constructora Del Norte SAC', '20123456789', 'Av. Larco 123, Trujillo');

-- Insertar un insumo
INSERT INTO inventario (nombre_producto, stock_actual, stock_minimo, unidad_medida) VALUES 
('Guantes de Nitrilo', 100, 20, 'caja'),
('Alcohol Medicinal', 50, 10, 'litro');