from app import create_app
from config import Config

app = create_app()

if __name__ == "__main__":
    print("=" * 55)
    print("  Focusio — AI Productivity System (FYP)")
    print("  URL: http://127.0.0.1:5000")
    print(f"  Admin: admin / Admin@2024!")
    print(f"  OpenAI:      {'[OK]' if Config.OPENAI_API_KEY else '[X] not set (built-in AI active)'}")
    print(f"  HuggingFace: {'[OK]' if Config.HF_API_KEY else '[WARN] free tier'}")
    print("=" * 55)
    app.run(host="0.0.0.0", port=5000, debug=True)