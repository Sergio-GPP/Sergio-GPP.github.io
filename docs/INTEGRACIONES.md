# Integraciones y dependencias de la web

| Elemento | Uso actual | Comprobación / precaución |
| --- | --- | --- |
| GitHub `Sergio-GPP/Sergio-GPP.github.io` | Código y publicación de la web estática | `main`, remoto `origin`, `CNAME` |
| GitHub Pages | Sirve `sergiogp.com` | Comprobar contenido en producción tras cada push |
| DNS gestionado por servidores `dns-parking.com` | Resolución del dominio | Verificar registros antes de modificar DNS; las IP actuales corresponden a GitHub Pages |
| Supabase, proyecto propio **SERGIO GP** (`qrnpvmxfzhyivmvayrha`, París), tabla `public."forms-sergiogp"` | Guarda nombre, email y mensaje del formulario en región UE y, con un disparador, crea o actualiza la ficha del contacto en el CRM de Sergio (`prospectos` + `interacciones`). Hasta el 11-12-2026 estaba en el proyecto ALDRAX. Sin JavaScript se muestra el correo directo | Clave publicable en el navegador; `anon` solo puede insertar tres columnas, con RLS y restricciones de longitud. No hay lectura pública. Redirigir a `gracias.html` solo tras respuesta HTTP correcta; ante error conservar el texto y evitar reintentos automáticos del formulario. Revisar el registro real en la tabla tras cambios; no guardar mensajes en Git |
| Avisos personales de formularios (Google Apps Script) | Cada fila nueva dispara `sergiogp_form_email` (pg_net) hacia la aplicación web de Apps Script de la cuenta de Google de Sergio, que envía el mensaje a `sergio@sergiogp.com` con «Responder a» del visitante. Código en `scripts/apps-script/aviso_formulario.gs`; migración `supabase/migrations/20261204_sergiogp_form_email.sql` | La URL de la implementación vive solo en Supabase Vault (`sergiogp_form_email_webhook`); no publicarla. Si se cambia la implementación, actualizar el secreto y probar con un registro ficticio identificado. Sin reintentos: ante un fallo de Google el mensaje sigue en la tabla. Sin relación con el sistema de Aldrax |
| Cloudinary | Fotos públicas de Sergio | Comprobar que las URL cargan y que su uso sigue autorizado |
| Google Fonts | Inter, Sora y JetBrains Mono | Recurso externo; revisar rendimiento y privacidad si se cambia |
| LinkedIn e Instagram | Enlaces públicos del perfil | Revisar que apuntan a los perfiles correctos |

La web sigue siendo estática y no contiene secretos ni conexiones con la agencia. `data.js` guarda contenido visible y traducciones, no credenciales. La documentación comparativa o estratégica de trabajo local se guarda en `docs/privado/` y queda fuera de Git.
