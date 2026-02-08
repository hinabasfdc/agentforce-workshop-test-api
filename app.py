import os
import json
from datetime import datetime
from flask import Flask, request, jsonify
from litellm import completion

from dotenv import load_dotenv
load_dotenv()

app = Flask(__name__)

# JSONレスポンスで日本語をそのまま表示するための設定
app.json.ensure_ascii = False

@app.route('/delivery', methods=['GET'])
def get_delivery_status():
    # APIキーの検証
    provided_key = request.args.get('api_key')
    expected_key = os.environ.get("API_KEY")

    if not expected_key or provided_key != expected_key:
        return jsonify({"error": "Unauthorized", "message": "Invalid or missing API key"}), 401

    # クエリパラメータ 'account_id'（取引先ID）を取得
    account_id = request.args.get('account_id', 'default_account')

    # 実行時の現在日時を取得（JSTなどのタイムゾーンが必要な場合は別途調整可能）
    now = datetime.now()
    current_time_str = now.strftime("%Y-%m-%d %H:%M:%S")

    # LLMへのプロンプト作成
    # 複数の配送データを含むJSON配列を生成するように指示
    prompt = f"""
    You are a logistics system AI. 
    Current System Time: {current_time_str}

    Generate a JSON array of delivery data for the company ID: "{account_id}".
    Each object in the array should have the following fields in Japanese:
    - tracking_number: A unique string starting with "TRK-"
    - status: One of "配送中", "遅延発生", "配達完了"
    - current_location: A city name or facility name in Japan
    - estimated_delivery: Estimated date/time or blank "" if estimated date/time unknown
    - message: A short status message in Japanese

    Return ONLY a raw JSON array. Do not include markdown code blocks.
    Generate 1 to 4 items.
    """

    try:
        # LiteLLMを使用してコンテンツ生成
        # api_key と base_url を環境変数から明示的にセット
        response = completion(
            model=f'heroku/{os.environ.get("INFERENCE_MODEL_ID")}', 
            messages=[{"role": "user", "content": prompt}],
            response_format={"type": "json_object"},
            api_key=os.environ.get("INFERENCE_KEY"),
            base_url=os.environ.get("INFERENCE_URL")
        )

        # テキスト抽出
        content = response.choices[0].message.content
        
        # 文字列をJSONとしてパース
        delivery_data = json.loads(content)
        
        # リスト形式の整形
        if isinstance(delivery_data, dict) and "data" in delivery_data:
            delivery_data = delivery_data["data"]
        elif isinstance(delivery_data, dict):
            # 単一オブジェクトが返った場合、キーが配列を持っているか確認
            potential_list = next(iter(delivery_data.values()), None)
            if isinstance(potential_list, list):
                delivery_data = potential_list
            else:
                delivery_data = [delivery_data]

        return jsonify(delivery_data)

    except Exception as e:
        print(f"Error calling LLM: {e}")
        # フォールバック：エラー時やタイムアウト時は空配列を返す
        return jsonify([])

if __name__ == '__main__':
    # Herokuではポート番号が環境変数から渡される
    port = int(os.environ.get("PORT", 8081))
    app.run(host='0.0.0.0', port=port)