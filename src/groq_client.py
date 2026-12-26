"""Groq chat adapter with a lightweight default and optional LangChain support."""
import json
import os


def configured():
    return bool(os.getenv('GROQ_API_KEY', '').strip())


def complete(messages, schema=None):
    """Return text or a validated Pydantic result. Callers handle provider errors."""
    if not configured():
        raise RuntimeError('Groq is not configured')
    model = os.getenv('GROQ_MODEL', 'llama-3.3-70b-versatile')
    if os.getenv('GYMBOT_LLM_BACKEND', 'sdk').lower() == 'langchain':
        from langchain_openai import ChatOpenAI
        llm = ChatOpenAI(api_key=os.environ['GROQ_API_KEY'],
                         base_url='https://api.groq.com/openai/v1', model=model,
                         temperature=0, timeout=20, max_retries=1)
        if schema:
            return llm.with_structured_output(schema, method='function_calling').invoke(messages)
        return llm.invoke(messages).content
    # The SDK avoids importing local ML frameworks on Windows.
    from openai import OpenAI
    client = OpenAI(api_key=os.environ['GROQ_API_KEY'],
                    base_url='https://api.groq.com/openai/v1', timeout=20, max_retries=1)
    formatted = [{'role': role, 'content': content} for role, content in messages]
    kwargs = {}
    if schema:
        formatted.insert(0, {'role': 'system', 'content':
                         'Return one JSON object matching this schema. ' +
                         json.dumps(schema.model_json_schema())})
        kwargs['response_format'] = {'type': 'json_object'}
    response = client.chat.completions.create(model=model, messages=formatted,
                                              temperature=0, max_tokens=1024, **kwargs)
    content = response.choices[0].message.content
    if not content:
        raise RuntimeError('Groq returned an empty response')
    return schema.model_validate_json(content) if schema else content


def connection_check():
    if not configured():
        return False, 'Groq is not configured.'
    try:
        response = complete([('user', 'Reply with the word ready.')])
        return bool(response.strip()), 'Groq responded successfully.'
    except Exception as exc:
        status = getattr(exc, 'status_code', None)
        return False, f'Groq request failed ({status or type(exc).__name__}).'
