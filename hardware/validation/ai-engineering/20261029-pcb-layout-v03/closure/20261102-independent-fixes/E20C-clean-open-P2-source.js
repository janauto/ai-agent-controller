if((await eda.dmt_Project.getCurrentProjectInfo()).uuid!=='99387c22eda1480dbc72a11b2276c97f')throw Error('wrong project');return{opened:await eda.dmt_EditorControl.openDocument('19f243ec3c122503')};
