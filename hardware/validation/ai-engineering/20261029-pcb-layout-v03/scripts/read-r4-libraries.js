if(identity.uuid!=='f23f330afa40ba2e')throw Error('Wrong R4');
const c=(await eda.sch_PrimitiveComponent.getAll()).find(c=>c.getState_Designator()==='C1');
return {projectLibrary:await eda.lib_LibrariesList.getProjectLibraryUuid(),personalLibrary:await eda.lib_LibrariesList.getPersonalLibraryUuid(),component:c,libraries:await eda.lib_LibrariesList.getAllLibrariesList()};
