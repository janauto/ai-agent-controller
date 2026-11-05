return {project:await eda.dmt_Project.getCurrentProjectInfo(),current:await eda.dmt_SelectControl.getCurrentDocumentInfo(),schematics:await eda.dmt_Schematic.getAllSchematicsInfo()};
