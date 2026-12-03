#include <COKit/COKit.hxx>
#include <android/log.h>
#include <jni.h>
#include <chrono>
#include <condition_variable>
#include <fstream>
#include <memory>
#include <mutex>
#include <stdexcept>
#include <string>
#include <vector>

extern "C" jboolean cokit_initialize(JNIEnv*, jstring, jstring, jstring, jobject);
extern "C" COKit* cokit_hook_2(const char*, const char*);

namespace {
void log(const std::string& value) {
    __android_log_write(ANDROID_LOG_INFO, "MoDocsProof", value.c_str());
}
std::string path(JNIEnv* env, jstring value) {
    const char* raw = env->GetStringUTFChars(value, nullptr);
    if (!raw) throw std::runtime_error("Missing path");
    std::string result(raw);
    env->ReleaseStringUTFChars(value, raw);
    return result;
}
void require(bool ok, const std::string& message) {
    if (!ok) throw std::runtime_error(message);
}

struct Completion {
    std::mutex mutex;
    std::condition_variable ready;
    std::string command;
    bool completed = false;

    static void callback(COKitCallbackType type, const char* json, void* data) {
        if (type != COKitCallbackType::UNO_COMMAND_RESULT || !json) return;
        auto& state = *static_cast<Completion*>(data);
        std::lock_guard lock(state.mutex);
        if (!state.command.empty() && std::string_view(json).find(state.command) != std::string_view::npos) {
            state.completed = true;
            state.ready.notify_one();
        }
    }

    void send(COKitDocument& doc, const char* uno, const char* arguments = nullptr) {
        {
            std::lock_guard lock(mutex);
            command = uno;
            completed = false;
        }
        doc.postUnoCommand(uno, arguments, true);
        std::unique_lock lock(mutex);
        require(ready.wait_for(lock, std::chrono::seconds(45), [&] { return completed; }),
                std::string("Command timeout ") + uno);
    }
};

void replace(Completion& state, COKitDocument& doc, const char* original, const char* replacement) {
    // All values are fixed synthetic fixture strings.
    std::string args = std::string(R"({"SearchItem.SearchString":{"type":"string","value":")")
        + original + R"("},"SearchItem.ReplaceString":{"type":"string","value":")" + replacement
        + R"("},"SearchItem.Command":{"type":"unsigned short","value":"3"}})";
    state.send(doc, ".uno:ExecuteSearch", args.c_str());
}
void edit(const std::string& name, COKitDocument& doc, Completion& state,
          const std::vector<char>& image) {
    if (name == "writer.docx") {
        replace(state, doc, "Original Windows document", "Edited offline on Android");
        replace(state, doc, "مستند عربي أصلي", "تم تعديل هذا المستند دون إنترنت");
        replace(state, doc, "Original table entry", "Edited table entry");
        state.send(doc, ".uno:GoToEndOfDoc");
    } else if (name == "calc.xlsx") {
        state.send(doc, ".uno:GoToCell", R"({"ToPoint":{"type":"string","value":"C2"}})");
        const std::string formula = "=A2*B2";
        require(doc.paste("text/plain;charset=utf-8", formula.data(), formula.size()), "Formula paste failed");
        state.send(doc, ".uno:GoToCell", R"({"ToPoint":{"type":"string","value":"C2"}})");
        state.send(doc, ".uno:Bold");
        state.send(doc, ".uno:BackgroundColor", R"({"BackgroundColor":{"type":"long","value":16574642}})");
        return;
    } else {
        replace(state, doc, "Original slide", "Edited slide offline");
    }
    require(doc.paste("image/png", image.data(), image.size()), "PNG paste failed");
}
}

extern "C" JNIEXPORT void JNICALL
Java_net_iegy_modocs_engineproof_Proof_roundtrip(JNIEnv* env, jclass, jstring data, jstring cache,
        jstring apk, jobject assets, jstring input, jstring output) {
    try {
        const std::string inputs = path(env, input), outputs = path(env, output);
        require(cokit_initialize(env, data, cache, apk, assets), "Android bootstrap failed");
        COKit* office = cokit_hook_2(nullptr, nullptr);
        require(office, "COKit initialization failed");
        log("Embedded engine " + office->getVersionInfo());
        std::ifstream file(inputs + "/added.png", std::ios::binary);
        std::vector<char> image(std::istreambuf_iterator<char>(file), {});
        require(!image.empty(), "Missing fixture image");
        for (const std::string name : {"writer.docx", "calc.xlsx", "impress.pptx"}) {
            Completion state;
            const auto target = "file://" + outputs + "/" + name;
            std::unique_ptr<COKitDocument> doc(office->documentLoad(("file://" + inputs + "/" + name).c_str()));
            require(bool(doc), "Unable to open " + name + ": " + office->getError());
            doc->initializeForRendering("{}");
            doc->registerCallback(Completion::callback, &state);
            log("Opened " + name);
            edit(name, *doc, state, image);
            require(doc->saveAs(target.c_str(), nullptr, nullptr), "Unable to save " + name);
            const auto type = doc->getDocumentType();
            doc.reset();
            doc.reset(office->documentLoad(target.c_str()));
            require(doc && doc->getDocumentType() == type, "Unable to reopen " + name);
            const std::string exported = "file://" + outputs.substr(0, outputs.rfind('/')) + "/reopened/" + name;
            require(doc->saveAs(exported.c_str(), nullptr, nullptr), "Re-export failed for " + name);
            log("Saved, reopened and exported " + name);
        }
    } catch (const std::exception& e) {
        env->ThrowNew(env->FindClass("java/lang/IllegalStateException"), e.what());
    }
}
