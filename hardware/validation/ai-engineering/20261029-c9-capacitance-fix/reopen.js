if(!await eda.dmt_EditorControl.closeDocument(identity.tabId))throw Error('close failed');const tab=await eda.dmt_EditorControl.openDocument(identity.uuid);return {tab};
