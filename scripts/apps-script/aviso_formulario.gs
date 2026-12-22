/**
 * Aviso por correo del formulario de sergiogp.com.
 *
 * Supabase llama a esta aplicación web cada vez que se guarda una fila en
 * public."forms-sergiogp" y el script envía el mensaje a DESTINO desde la
 * cuenta de Google de Sergio. La URL de la implementación se guarda solo en
 * Supabase Vault ("sergiogp_form_email_webhook"); no publicarla en la web ni en Git.
 *
 * Implementar > Nueva implementación > Aplicación web
 *   Ejecutar como: Yo · Quién tiene acceso: Cualquier usuario
 */
const DESTINO = 'sergio@sergiogp.com';
const SUPABASE_TABLA =
  'https://supabase.com/dashboard/project/qrnpvmxfzhyivmvayrha/editor';

function doPost(e) {
  try {
    const datos = JSON.parse((e && e.postData && e.postData.contents) || '{}');
    const nombre = limpiar_(datos.name, 100).replace(/\s+/g, ' ');
    const email = limpiar_(datos.email, 254);
    const mensaje = limpiar_(datos.message, 5000);
    if (!nombre || !email || !mensaje) {
      return responder_({ ok: false, error: 'faltan campos' });
    }
    enviarAviso_({
      id: limpiar_(datos.id, 64),
      fecha: limpiar_(datos.created_at, 64),
      nombre: nombre,
      email: email,
      mensaje: mensaje,
    });
    return responder_({ ok: true });
  } catch (err) {
    console.error(err);
    return responder_({ ok: false, error: 'error interno' });
  }
}

/** Ejecutar una vez desde el editor para autorizar el envío y ver un ejemplo. */
function probar() {
  enviarAviso_({
    id: 'prueba-manual',
    fecha: new Date().toISOString(),
    nombre: 'Prueba desde Apps Script',
    email: DESTINO,
    mensaje: 'Si lees esto, el script puede enviarte avisos del formulario.',
  });
}

function enviarAviso_(f) {
  const emailValido = /^[^\s@]+@[^\s@]+\.[^\s@]+$/.test(f.email);
  const texto = [
    'Nuevo mensaje desde el formulario de sergiogp.com',
    '',
    'Nombre: ' + f.nombre,
    'Email: ' + f.email,
    'Fecha: ' + f.fecha,
    '',
    f.mensaje,
    '',
    '---',
    'Responde a este correo para contestar directamente.',
    'Registro ' + f.id + ' en Supabase: ' + SUPABASE_TABLA,
  ].join('\n');
  const html =
    '<p><strong>Nuevo mensaje desde el formulario de sergiogp.com</strong></p>' +
    '<p>Nombre: ' + escapar_(f.nombre) + '<br>Email: ' + escapar_(f.email) +
    '<br>Fecha: ' + escapar_(f.fecha) + '</p>' +
    '<p style="white-space:pre-wrap">' + escapar_(f.mensaje) + '</p>' +
    '<hr><p style="color:#666;font-size:12px">Responde a este correo para contestar directamente.<br>' +
    'Registro ' + escapar_(f.id) + ' en <a href="' + SUPABASE_TABLA + '">Supabase</a>.</p>';
  const opciones = { name: 'Formulario sergiogp.com', htmlBody: html };
  if (emailValido) opciones.replyTo = f.email;
  MailApp.sendEmail(DESTINO, 'Nuevo mensaje de ' + f.nombre + ' (sergiogp.com)', texto, opciones);
}

function limpiar_(valor, max) {
  return String(valor == null ? '' : valor).trim().slice(0, max);
}

function escapar_(s) {
  return String(s)
    .replace(/&/g, '&amp;')
    .replace(/</g, '&lt;')
    .replace(/>/g, '&gt;')
    .replace(/"/g, '&quot;');
}

function responder_(obj) {
  return ContentService.createTextOutput(JSON.stringify(obj)).setMimeType(
    ContentService.MimeType.JSON
  );
}
