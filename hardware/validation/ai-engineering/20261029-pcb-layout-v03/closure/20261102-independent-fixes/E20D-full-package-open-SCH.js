if((await eda.dmt_Project.getCurrentProjectInfo()).uuid!=='e2219daca505415e9a0e0d57bbb42d32')throw Error('wrong project');return{opened:await eda.dmt_EditorControl.openDocument('616bf5662e49badb')};
