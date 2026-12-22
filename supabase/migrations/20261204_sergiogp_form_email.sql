-- Email Sergio each time the personal website saves a contact form.
-- The Google Apps Script web app (scripts/apps-script/aviso_formulario.gs)
-- sends the message from Sergio's own Google account. Its deployment URL is
-- stored in Vault as "sergiogp_form_email_webhook", never in Git or the site.
-- The row in forms-sergiogp stays the source of truth: a notification failure
-- never blocks or discards a submission.
create extension if not exists pg_net with schema extensions;

create schema if not exists sergiogp_private;
revoke all on schema sergiogp_private from public, anon, authenticated;

create or replace function sergiogp_private.email_form_submission()
returns trigger
language plpgsql
security definer
set search_path = ''
as $$
declare
  webhook_url text;
begin
  select decrypted_secret into webhook_url
  from vault.decrypted_secrets
  where name = 'sergiogp_form_email_webhook'
  limit 1;

  if webhook_url is null then
    raise warning 'sergiogp form email webhook is not configured';
    return new;
  end if;

  perform net.http_post(
    url := webhook_url,
    body := jsonb_build_object(
      'id', new.id,
      'created_at', new.created_at,
      'name', new.name,
      'email', new.email,
      'message', new.message
    ),
    headers := jsonb_build_object('Content-Type', 'application/json'),
    timeout_milliseconds := 20000
  );
  return new;
exception when others then
  raise warning 'sergiogp form email could not be queued (%)', sqlstate;
  return new;
end;
$$;

revoke all on function sergiogp_private.email_form_submission()
  from public, anon, authenticated;

drop trigger if exists sergiogp_form_email on public."forms-sergiogp";
create trigger sergiogp_form_email
  after insert on public."forms-sergiogp"
  for each row execute function sergiogp_private.email_form_submission();
