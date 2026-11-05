const lib='97be4eb72ce146b1b2c83b2b56b91851';
return {
 symbol:await eda.lib_Symbol.getDocumentSource('1aa6bd8c440e41d195ce3e66c8eee6aa',lib),
 horizontal:await eda.lib_Footprint.getDocumentSource('ab334d68894b446cba8ee312f86bfc30',lib),
 vertical:await eda.lib_Footprint.getDocumentSource('278758037beb4375b03baa844ce1b068',lib),
 resistor:await eda.lib_Device.get('28a74dd3952b4f9ea34d0e46d284d957',lib),
 buffer:await eda.lib_Device.get('544cceb02aa34f24ab48761a08ba4bdc',lib)
};
