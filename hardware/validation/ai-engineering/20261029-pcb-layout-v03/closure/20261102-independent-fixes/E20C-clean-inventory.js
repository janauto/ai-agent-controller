const p=await eda.dmt_Project.getCurrentProjectInfo();if(p.uuid!=='99387c22eda1480dbc72a11b2276c97f')throw Error('wrong project');return{p,schematics:await eda.dmt_Schematic.getAllSchematicsInfo()};
