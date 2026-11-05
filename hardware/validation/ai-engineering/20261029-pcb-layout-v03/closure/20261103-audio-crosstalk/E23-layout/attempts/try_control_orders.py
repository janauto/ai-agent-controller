from pathlib import Path
import subprocess
C=Path('/tmp/pack-v03-e21-cache');base=(C/'e23_pullup_route.py').read_text()
for order in [('CHG_INT','I2C_SDA','I2C_SCL'),('I2C_SDA','CHG_INT','I2C_SCL'),('CHG_INT','I2C_SCL','I2C_SDA')]:
 name='E23-control-order-'+'-'.join(x.replace('I2C_','').replace('_INT','')for x in order);s=base.replace('for label,n,s,e,sl,el in requests:',"requests.sort(key=lambda q: {'3V3':0,"+','.join(repr(n)+':'+str(i+1)for i,n in enumerate(order))+",'USB_VBUS_SENSE':4}[q[1]])\nfor label,n,s,e,sl,el in requests:").replace('E23-H21-pullup-route',name)
 script=C/(name+'.py');script.write_text(s)
 with(C/(name+'.log')).open('w')as log:out=subprocess.run(['python3',str(script)],stdout=log,stderr=subprocess.STDOUT)
 print(name,out.returncode,flush=True)
