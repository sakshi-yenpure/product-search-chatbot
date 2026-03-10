from flask import Flask, render_template, request, jsonify
import chromadb
import math
import json

app = Flask(__name__)

client = chromadb.PersistentClient(path="./chroma_db")

collection = client.get_or_create_collection(
    name="product_collection"
)

@app.route('/')
def home():
    return render_template('index.html')


@app.route('/search', methods=['POST'])
def search():
    query = request.form.get('query', '').strip()

    if not query:
        return render_template('index.html', results=[], results_count=0)

    all_products = collection.get(
        include=["documents", "metadatas"]
    )

    query_lower = query.lower()
    formatted_results = []

    ids = all_products.get("ids", [])
    documents = all_products.get("documents", [])
    metadatas = all_products.get("metadatas", [])

    for idx, doc, metadata in zip(ids, documents, metadatas):
        metadata = metadata or {}
        title = str(metadata.get("title", ""))
        document_text = str(doc or "")

        if query_lower in title.lower() or query_lower in document_text.lower():
            formatted_results.append({
                "document": document_text,
                "metadata": metadata,
                "distance": None,
                "id": idx
            })

    return render_template(
        'index.html',
        query=query,
        results=formatted_results,
        results_count=len(formatted_results)
    )


@app.route('/chat', methods=['POST', 'GET'])
def chat():
    data = request.get_json(silent=True) or {}
    message = str(data.get('message', '')).strip() if isinstance(data, dict) else ''
    if not message:
        if request.form:
            message = str(request.form.get('message', '')).strip()
    if not message and request.data:
        try:
            raw = request.data.decode('utf-8')
            j = json.loads(raw)
            if isinstance(j, dict):
                message = str(j.get('message', '')).strip()
        except Exception:
            message = message
    if not message:
        message = str(request.args.get('message', '')).strip()
    if not message:
        return jsonify({"reply": "Please enter a question about the products.", "sources": []})
    try:
        results = collection.query(query_texts=[message], n_results=5)
    except Exception:
        return jsonify({"reply": "The product knowledge base is not ready. Please import products first.", "sources": []})
    docs = results.get("documents", [[]])[0] if results.get("documents") else []
    metas = results.get("metadatas", [[]])[0] if results.get("metadatas") else []
    dists = results.get("distances", [[]])[0] if results.get("distances") else []
    items = []
    for i in range(min(len(docs), len(metas))):
        m = metas[i] or {}
        title = str(m.get("title", "")).strip()
        price = str(m.get("price", "")).strip()
        url = str(m.get("url", "")).strip()
        image = str(m.get("image_url", "")).strip()
        score = None
        if i < len(dists) and dists[i] is not None:
            try:
                score = 1 - float(dists[i])
            except Exception:
                score = None
        snippet = (docs[i] or "")[:160]
        items.append({"title": title, "price": price, "url": url, "image": image, "score": score, "snippet": snippet})
    if not items:
        return jsonify({"reply": "I couldn't find matching products. Try different keywords.", "sources": []})
    top = items[:3]
    lines = []
    for idx, it in enumerate(top, start=1):
        parts = []
        if it["title"]:
            parts.append(it["title"])
        if it["price"]:
            parts.append(f"€{it['price']}")
        if it["url"]:
            parts.append(it["url"])
        line = f"{idx}. " + " — ".join(parts)
        lines.append(line)
    reply = "Here are relevant products:\n" + "\n".join(lines)
    return jsonify({"reply": reply, "sources": items})


if __name__ == "__main__":
    app.run(debug=True, port=5001)
