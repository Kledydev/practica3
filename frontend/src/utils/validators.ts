import { z } from 'zod'

/**
 * Esquemas de validacion del frontend.
 *
 * Reflejan las reglas del backend (`backend/app/schemas/auth.py`): si el
 * backend acepta algo que aqui se rechaza, el usuario ve un error tarde;
 * si aqui se acepta algo que el backend rechaza, el error es confuso.
 */

export const emailSchema = z
  .string()
  .min(1, 'El correo electronico es obligatorio.')
  .email('El correo electronico no tiene un formato valido.')
  .transform((valor) => valor.trim().toLowerCase())

export const passwordSchema = z
  .string()
  .min(8, 'La contrasena debe tener al menos 8 caracteres.')
  .max(128, 'La contrasena es demasiado larga.')
  .refine((valor) => /[a-zA-Z]/.test(valor), {
    message: 'La contrasena debe incluir al menos una letra.',
  })
  .refine((valor) => /\d/.test(valor), {
    message: 'La contrasena debe incluir al menos un numero.',
  })

export const usernameSchema = z
  .string()
  .min(3, 'El nombre de usuario debe tener al menos 3 caracteres.')
  .max(64, 'El nombre de usuario es demasiado largo.')
  .regex(
    /^[a-zA-Z0-9_.-]+$/,
    'Solo puede llevar letras, numeros, punto, guion y guion bajo.',
  )
  .transform((valor) => valor.trim())

/** Esquema del formulario de registro. */
export const registerSchema = z.object({
  email: emailSchema,
  username: usernameSchema,
  password: passwordSchema,
  full_name: z.string().max(160, 'El nombre es demasiado largo.').optional(),
})

export type RegisterInput = z.infer<typeof registerSchema>

/** Esquema del formulario de inicio de sesion. */
export const loginSchema = z.object({
  email: emailSchema,
  password: z.string().min(1, 'La contrasena es obligatoria.'),
})

export type LoginInput = z.infer<typeof loginSchema>
