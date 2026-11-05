if(identity.uuid!=='183eade16289b6d5')throw Error('Wrong router trial');
return {identity,result:await eda.pcb_Document.autoRouting({layers:[1,2],RoutingNets:['I2C_SDA','I2C_SCL','CHG_INT','IMU_INT','MCU_EN','BOOT_N']})};
