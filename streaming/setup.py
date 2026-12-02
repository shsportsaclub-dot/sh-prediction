"""Create local origin configuration; never prints publishing secrets."""
import argparse
import json
import os
from pathlib import Path
import re
import secrets
from urllib.parse import urlsplit


def prepare(domain, origins, destination):
    if not re.fullmatch(r'[a-zA-Z0-9](?:[a-zA-Z0-9.-]{0,251}[a-zA-Z0-9])?', domain) or '.' not in domain:
        raise ValueError('a DNS hostname is required')
    for origin in origins:
        p = urlsplit(origin)
        if p.scheme != 'https' or not p.netloc or p.path or p.query or p.fragment or p.username or p.password:
            raise ValueError('each allowed origin must be HTTPS scheme and host only')
    content = '\n'.join(['MEDIA_DOMAIN='+domain,'PUBLISH_PASSWORD='+secrets.token_hex(24),
                        'SRT_PASSPHRASE='+secrets.token_hex(16),
                        'HLS_ORIGINS='+json.dumps(origins,separators=(',',':')),''])
    fd = os.open(destination, os.O_WRONLY|os.O_CREAT|os.O_EXCL, 0o600)
    with os.fdopen(fd,'w') as f:f.write(content)


if __name__ == '__main__':
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument('--domain',required=True)
    p.add_argument('--origin',action='append',required=True)
    args=p.parse_args()
    prepare(args.domain,args.origin,Path(__file__).with_name('.env'))
    print('Created origin configuration. Run docker compose up -d from streaming/.')
