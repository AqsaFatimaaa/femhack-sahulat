"""Run once on your laptop:  pip install cryptography   then   python gen_keypair.py
Creates:
  rsa_key.p8        -> PRIVATE key. Goes ONLY into AWS Secrets Manager. Never share or commit it.
  rsa_key.pub.txt   -> PUBLIC key body (one line). Pasted into the Snowflake CREATE USER command.
"""
from cryptography.hazmat.primitives import serialization
from cryptography.hazmat.primitives.asymmetric import rsa

key = rsa.generate_private_key(public_exponent=65537, key_size=2048)

private_pem = key.private_bytes(
    encoding=serialization.Encoding.PEM,
    format=serialization.PrivateFormat.PKCS8,
    encryption_algorithm=serialization.NoEncryption(),
)
public_pem = key.public_key().public_bytes(
    encoding=serialization.Encoding.PEM,
    format=serialization.PublicFormat.SubjectPublicKeyInfo,
)

with open("rsa_key.p8", "wb") as f:
    f.write(private_pem)

# Snowflake wants the key without the BEGIN/END lines and without line breaks
public_body = "".join(public_pem.decode().splitlines()[1:-1])
with open("rsa_key.pub.txt", "w") as f:
    f.write(public_body)

print("Done. Public key (paste into Snowflake):")
print(public_body)
