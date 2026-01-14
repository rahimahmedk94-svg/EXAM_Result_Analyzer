import sys, json, os, traceback

method = sys.argv[1] if len(sys.argv) > 1 else ''
model_name = sys.argv[2] if len(sys.argv) > 2 else ''
prompt = sys.stdin.read()

out = {'text': None, 'error': None, 'debug': None}
try:
    try:
        import google.generativeai as genai
    except Exception as ex:
        out['error'] = f'Import google.generativeai failed: {ex}'
        out['debug'] = traceback.format_exc()
        print(json.dumps(out, ensure_ascii=False))
        sys.exit(0)

    try:
        genai.configure(api_key=os.getenv('GEMINI_API_KEY'))
    except Exception:
        # non-fatal; may be handled by caller
        pass

    # Helper to record attribute availability
    def _has_attr(obj, name):
        try:
            return hasattr(obj, name)
        except Exception:
            return False

    # Dispatch to selected method with detailed errors
    if method == 'generate_text':
        if not _has_attr(genai, 'generate_text'):
            out['error'] = 'genai.generate_text is not available in this client'
            print(json.dumps(out, ensure_ascii=False))
            sys.exit(0)
        try:
            resp = genai.generate_text(model=model_name, prompt=prompt)
        except Exception as ex:
            out['error'] = f'generate_text call failed: {ex}'
            out['debug'] = traceback.format_exc()
            print(json.dumps(out, ensure_ascii=False))
            sys.exit(0)

    elif method == 'TextGenerationModel':
        if not _has_attr(genai, 'TextGenerationModel'):
            out['error'] = 'TextGenerationModel class not available in client'
            print(json.dumps(out, ensure_ascii=False))
            sys.exit(0)
        try:
            m = genai.TextGenerationModel()
            if _has_attr(m, 'generate'):
                resp = m.generate(model=model_name, prompt=prompt)
            else:
                resp = m.generate(prompt=prompt)
        except Exception as ex:
            out['error'] = f'TextGenerationModel call failed: {ex}'
            out['debug'] = traceback.format_exc()
            print(json.dumps(out, ensure_ascii=False))
            sys.exit(0)

    elif method == 'GenerativeModel':
        if not _has_attr(genai, 'GenerativeModel'):
            out['error'] = 'GenerativeModel class not available in client'
            print(json.dumps(out, ensure_ascii=False))
            sys.exit(0)
        try:
            gm = genai.GenerativeModel(model_name)
            if _has_attr(gm, 'generate_content'):
                resp = gm.generate_content(prompt)
            elif _has_attr(gm, 'generate'):
                resp = gm.generate(prompt=prompt)
            else:
                out['error'] = 'No generation method available on GenerativeModel'
                print(json.dumps(out, ensure_ascii=False))
                sys.exit(0)
        except Exception as ex:
            out['error'] = f'GenerativeModel call failed: {ex}'
            out['debug'] = traceback.format_exc()
            print(json.dumps(out, ensure_ascii=False))
            sys.exit(0)

    else:
        out['error'] = 'Invalid method parameter'
        print(json.dumps(out, ensure_ascii=False))
        sys.exit(0)

    # Extract text following variants
    if resp is None:
        out['error'] = 'No response from method'
    elif hasattr(resp, 'text') and resp.text:
        out['text'] = resp.text
    elif isinstance(resp, dict) and 'candidates' in resp and resp['candidates']:
        out['text'] = resp['candidates'][0].get('output')
    elif hasattr(resp, 'candidates') and resp.candidates:
        cand = resp.candidates[0]
        out['text'] = getattr(cand, 'output', None) or (cand.get('output') if isinstance(cand, dict) else None)
    else:
        out['error'] = 'No textual response'

except Exception as e:
    out['error'] = str(e)
    out['debug'] = traceback.format_exc()

print(json.dumps(out, ensure_ascii=False))