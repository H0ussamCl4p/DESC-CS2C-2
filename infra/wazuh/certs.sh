set -e
cd /certs
[ -f ready ] && exit 0
openssl req -x509 -newkey rsa:2048 -nodes -days 365 -subj "/O=DESC/CN=root-ca" -keyout root-ca-key.pem -out root-ca.pem
for name in indexer manager dashboard admin; do
  host=wazuh.$name
  [ $name = admin ] && host=admin
  openssl req -newkey rsa:2048 -nodes -subj "/O=DESC/CN=$host" -keyout $name-key.pem -out $name.csr
  printf "subjectAltName=DNS:$host,DNS:localhost" > extensions
  openssl x509 -req -in $name.csr -CA root-ca.pem -CAkey root-ca-key.pem -CAcreateserial -days 365 -extfile extensions -out $name.pem
done
rm -f *.csr *.srl extensions root-ca-key.pem
chown 1000:1000 *.pem
chmod 444 *.pem
touch ready
