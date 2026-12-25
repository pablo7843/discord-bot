-- Ejecutar en Supabase → SQL Editor. Sirve para instalar desde cero y para actualizar
-- una tabla de versiones anteriores: se puede repetir y no borra nada.
begin;

create table if not exists public.recordatorios (
    id               bigint generated always as identity primary key,
    usuario_id       bigint      not null,
    tarea            text        not null,
    descripcion      text,
    fecha_ejecucion  timestamptz not null,
    completado       boolean     not null default false,
    preaviso_enviado boolean     not null default false
);

alter table public.recordatorios
    add column if not exists avisado boolean not null default false,
    add column if not exists repetir text
        check (repetir in ('diario', 'laborables', 'semanal', 'mensual')),
    -- Idioma de Discord de la persona, para escribirle el aviso en él: es-ES, en-US…
    add column if not exists idioma text not null default 'es';

update public.recordatorios set completado = false where completado is null;
update public.recordatorios set preaviso_enviado = false where preaviso_enviado is null;
alter table public.recordatorios
    alter column completado set default false,
    alter column completado set not null,
    alter column preaviso_enviado set default false,
    alter column preaviso_enviado set not null;

create index if not exists recordatorios_por_avisar
    on public.recordatorios (fecha_ejecucion) where not completado and not avisado;
create index if not exists recordatorios_por_usuario
    on public.recordatorios (usuario_id, fecha_ejecucion);

-- Sin políticas: solo entra la clave secreta del bot, nunca la pública.
alter table public.recordatorios enable row level security;

commit;
