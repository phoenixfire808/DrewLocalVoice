#include <chrono>
#include <cstdint>
#include <fstream>
#include <iomanip>
#include <iostream>
#include <sstream>
#include <stdexcept>
#include <string>
#include <vector>

#include <ctranslate2/models/whisper.h>
#include <ctranslate2/storage_view.h>
#include <ctranslate2/types.h>

namespace {

struct Args {
  std::string model;
  std::string features;
  std::string compute_type = "int8_float16";
  int device_index = 0;
  int runs = 3;
};

std::string json_escape(const std::string& value) {
  std::ostringstream out;
  for (const unsigned char ch : value) {
    switch (ch) {
      case '"': out << "\\\""; break;
      case '\\': out << "\\\\"; break;
      case '\n': out << "\\n"; break;
      case '\r': out << "\\r"; break;
      case '\t': out << "\\t"; break;
      default:
        if (ch < 0x20) {
          out << "\\u" << std::hex << std::setw(4) << std::setfill('0')
              << static_cast<int>(ch) << std::dec;
        } else {
          out << ch;
        }
    }
  }
  return out.str();
}

void print_help() {
  std::cout << R"({"status":"ok","language":"c++","usage":"--model PATH --features PATH [--compute int8_float16] [--runs N] [--device-index N]"})" << '\n';
}

Args parse_args(int argc, char** argv) {
  Args args;
  for (int i = 1; i < argc; ++i) {
    const std::string flag = argv[i];
    if (flag == "--help" || flag == "-h") {
      print_help();
      std::exit(0);
    }
    if (i + 1 >= argc)
      throw std::invalid_argument("missing value for " + flag);
    const std::string value = argv[++i];
    if (flag == "--model") args.model = value;
    else if (flag == "--features") args.features = value;
    else if (flag == "--compute") args.compute_type = value;
    else if (flag == "--device-index") args.device_index = std::stoi(value);
    else if (flag == "--runs") args.runs = std::max(1, std::stoi(value));
    else throw std::invalid_argument("unknown argument: " + flag);
  }
  if (args.model.empty() || args.features.empty())
    throw std::invalid_argument("--model and --features are required");
  return args;
}

struct Features {
  std::uint32_t mel_bins = 0;
  std::uint32_t frames = 0;
  std::vector<float> values;
};

Features read_features(const std::string& path) {
  std::ifstream input(path, std::ios::binary);
  if (!input)
    throw std::runtime_error("cannot open features: " + path);
  Features result;
  input.read(reinterpret_cast<char*>(&result.mel_bins), sizeof(result.mel_bins));
  input.read(reinterpret_cast<char*>(&result.frames), sizeof(result.frames));
  if (!input || result.mel_bins == 0 || result.frames == 0)
    throw std::runtime_error("invalid feature header");
  result.values.resize(static_cast<size_t>(result.mel_bins) * result.frames);
  input.read(reinterpret_cast<char*>(result.values.data()),
             static_cast<std::streamsize>(result.values.size() * sizeof(float)));
  if (!input)
    throw std::runtime_error("feature payload is truncated");
  return result;
}

std::string sequence_text(const ctranslate2::models::WhisperGenerationResult& result) {
  if (result.sequences.empty())
    return {};
  std::ostringstream text;
  for (const auto& token : result.sequences.front())
    text << token;
  return text.str();
}

double elapsed_seconds(const std::chrono::steady_clock::time_point start) {
  return std::chrono::duration<double>(std::chrono::steady_clock::now() - start).count();
}

}  // namespace

int main(int argc, char** argv) {
  try {
    const Args args = parse_args(argc, argv);
    const Features raw = read_features(args.features);
    const auto compute_type = ctranslate2::str_to_compute_type(args.compute_type);

    const auto load_start = std::chrono::steady_clock::now();
    ctranslate2::models::Whisper whisper(
        args.model, ctranslate2::Device::CUDA, compute_type, {args.device_index});
    const double model_load_seconds = elapsed_seconds(load_start);
    if (raw.mel_bins != whisper.n_mels())
      throw std::runtime_error("feature mel-bin count does not match model: got "
                               + std::to_string(raw.mel_bins) + ", expected "
                               + std::to_string(whisper.n_mels()));

    ctranslate2::StorageView features(
        {1, static_cast<ctranslate2::dim_t>(raw.mel_bins),
         static_cast<ctranslate2::dim_t>(raw.frames)},
        raw.values);
    const std::vector<std::vector<std::string>> prompts = {{
        "<|startoftranscript|>", "<|en|>", "<|transcribe|>"}};
    ctranslate2::models::WhisperOptions options;
    options.beam_size = 1;
    options.num_hypotheses = 1;
    options.max_length = 448;
    options.sampling_topk = 1;

    const auto first_start = std::chrono::steady_clock::now();
    auto first_future = whisper.generate(features, prompts, options);
    const auto first_result = first_future.front().get();
    const double first_decode_seconds = elapsed_seconds(first_start);

    std::vector<double> repeat_seconds;
    repeat_seconds.reserve(static_cast<size_t>(args.runs));
    std::string text = sequence_text(first_result);
    for (int i = 0; i < args.runs; ++i) {
      const auto start = std::chrono::steady_clock::now();
      auto futures = whisper.generate(features, prompts, options);
      const auto result = futures.front().get();
      repeat_seconds.push_back(elapsed_seconds(start));
      if (text.empty())
        text = sequence_text(result);
    }

    std::cout << std::fixed << std::setprecision(4)
              << "{\"status\":\"ok\",\"language\":\"c++\","
              << "\"compute_type\":\"" << json_escape(args.compute_type) << "\","
              << "\"mel_bins\":" << raw.mel_bins << ",\"frames\":" << raw.frames << ","
              << "\"model_load_seconds\":" << model_load_seconds << ","
              << "\"first_decode_seconds\":" << first_decode_seconds << ",\"repeat_decode_seconds\":[";
    for (size_t i = 0; i < repeat_seconds.size(); ++i) {
      if (i) std::cout << ',';
      std::cout << repeat_seconds[i];
    }
    std::cout << "],\"text\":\"" << json_escape(text) << "\"}\n";
    return 0;
  } catch (const std::exception& error) {
    std::cerr << "native benchmark error: " << error.what() << '\n';
    return 2;
  }
}
