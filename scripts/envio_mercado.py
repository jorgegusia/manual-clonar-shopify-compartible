"""Cambia la tarifa de envío que ve el checkout (la del MERCADO, no la del perfil). Toma el primer mercado y su primera tarifa fija.
Uso: python3 -I envio_mercado.py TIENDA "NOMBRE" PRECIO MONEDA DIAS_MIN DIAS_MAX"""
import json,os,sys,subprocess,tempfile,time
STORE=sys.argv[1]
def gql(q,v=None):
    with tempfile.NamedTemporaryFile("w",suffix=".json",delete=False) as tf: json.dump(v or {},tf)
    try:
        for i in range(4):
            r=subprocess.run(["shopify","store","execute","-s",STORE,"--allow-mutations","-j","--variable-file",tf.name,"-q",q],capture_output=True,text=True,stdin=subprocess.DEVNULL)
            if "{" in r.stdout:
                d=json.loads(r.stdout[r.stdout.index("{"):]); return d.get("data",d)
            err=(r.stdout+r.stderr)[-900:]
            if i==3 or "failed, reason" not in err and "ETIMEDOUT" not in err and "rottl" not in err and "fetch" not in err: raise RuntimeError(err)
            time.sleep(4)
    finally: os.unlink(tf.name)
m=gql('{markets(first:3){nodes{id name delivery{shipping{optionDefinitions(first:10){nodes{id ... on DeliveryFlatRateOptionDefinition{name rateGroups(first:5){nodes{id rate{price{amount} transitTimeMinSeconds transitTimeMaxSeconds}}}}}}}}}}}')['markets']['nodes'][0]; print(m)
o=m['delivery']['shipping']['optionDefinitions']['nodes'][0]
print(gql("mutation($id:ID!,$i:MarketUpdateInput!){marketUpdate(id:$id,input:$i){userErrors{field message}}}",{"id":m['id'],"i":{"delivery":{"shipping":{"optionDefinitionsToUpdate":[{"flatRate":{"id":o['id'],"name":sys.argv[2],"rateGroupsToUpdate":[{"id":o['rateGroups']['nodes'][0]['id'],"rate":{"price":{"amount":sys.argv[3],"currencyCode":sys.argv[4]},"transitTimeMinSeconds":int(sys.argv[5])*86400,"transitTimeMaxSeconds":int(sys.argv[6])*86400}}]}}]}}}}))
