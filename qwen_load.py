


from pylolm import Llama

model = Llama(
    "/storage/emulated/0/AI/models/qwen2.5-0.5b-instruct-q4.gguf",
    n_ctx=2048,
    n_threads=4
)

print("Qwen loaded successfully!")



"""
Note:

Maybe name this program 'qwen_load.py'

"""
