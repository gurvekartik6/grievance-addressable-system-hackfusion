"""Opt-in read-only PostgreSQL backup. Streams the dump directly into age encryption."""
import configparser
import hashlib
import os
import re
import subprocess
import tempfile
from datetime import datetime, timezone
from pathlib import Path

def main():
    required=['PGSERVICEFILE','PGSERVICE','JANSAHAYAK_BACKUP_EXPECTED_HOST','JANSAHAYAK_BACKUP_DIRECTORY','JANSAHAYAK_BACKUP_RECIPIENT_FILE']
    if any(not os.environ.get(k) for k in required):
        raise SystemExit('Configure the private backup service, verified host, destination and age recipients')
    service=os.environ['PGSERVICE']
    if not re.fullmatch(r'[A-Za-z0-9_.-]+',service):
        raise SystemExit('Invalid PostgreSQL service name')
    service_file=Path(os.environ['PGSERVICEFILE']).resolve(strict=True)
    recipient_file=Path(os.environ['JANSAHAYAK_BACKUP_RECIPIENT_FILE']).resolve(strict=True)
    directory=Path(os.environ['JANSAHAYAK_BACKUP_DIRECTORY']).resolve(strict=True)
    if not directory.is_dir() or directory.stat().st_mode & 0o077 or service_file.stat().st_mode & 0o077:
        raise SystemExit('Backup directory and service configuration must be private (0700 / 0600)')
    config=configparser.ConfigParser(interpolation=None)
    config.read(service_file)
    if not config.has_section(service):
        raise SystemExit('Backup service not configured')
    connection=config[service]
    host=connection.get('host','')
    if host!=os.environ['JANSAHAYAK_BACKUP_EXPECTED_HOST'] or '-pooler.' in host or connection.get('sslmode')!='verify-full':
        raise SystemExit('Explicit direct host and verify-full TLS required')
    # Ignore inherited libpq connection overrides; use the explicitly checked service only.
    env={k:v for k,v in os.environ.items() if not k.startswith('PG') or k in ('PGSERVICEFILE','PGPASSFILE')}
    env['PGSERVICEFILE']=str(service_file)
    env['PGCONNECT_TIMEOUT']='15'
    timestamp=datetime.now(timezone.utc).strftime('%Y%m%dT%H%M%S%fZ')
    output=directory/('jansahayak-'+timestamp+'.dump.age')
    fd,tmp=tempfile.mkstemp(prefix='.backup-',dir=directory)
    os.close(fd)
    pending=Path(tmp)
    dump=None
    try:
        with pending.open('wb') as encrypted:
            dump=subprocess.Popen(['pg_dump','--no-password','--format=custom','--no-owner','--no-privileges','--dbname=service='+service],stdout=subprocess.PIPE,stderr=subprocess.DEVNULL,env=env)
            try:
                enc=subprocess.run(['age','--encrypt','--recipients-file',str(recipient_file)],stdin=dump.stdout,stdout=encrypted,stderr=subprocess.DEVNULL,timeout=3600)
            finally:
                dump.stdout.close()
            if dump.wait(timeout=30)!=0 or enc.returncode!=0:
                raise RuntimeError('Backup or encryption failed')
            encrypted.flush()
            os.fsync(encrypted.fileno())
        digest=hashlib.sha256()
        with pending.open('rb') as source:
            for chunk in iter(lambda:source.read(1024*1024),b''):
                digest.update(chunk)
        if pending.stat().st_size==0:
            raise RuntimeError('Empty encrypted archive')
        # Hard link refuses to overwrite an existing archive.
        os.link(pending,output)
        manifest=output.with_suffix(output.suffix+'.sha256')
        with os.fdopen(os.open(manifest,os.O_WRONLY|os.O_CREAT|os.O_EXCL,0o600),'w') as checksum:
            checksum.write(digest.hexdigest()+'  '+output.name+'\n')
        print('Encrypted backup and checksum created:',output.name)
    except Exception:
        raise SystemExit('Backup failed; consult the operator without printing database credentials') from None
    finally:
        if dump is not None and dump.poll() is None:
            dump.kill()
            dump.wait()
        pending.unlink(missing_ok=True)

if __name__=='__main__':
    main()
