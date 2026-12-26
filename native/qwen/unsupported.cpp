// Keep installation and standard OCR available on legacy 32-bit devices.
// OfflineAI checks Process.is64Bit before offering any model downloads.
extern "C" int course_qwen_supported(){return 0;}
