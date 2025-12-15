import google.generativeai as genai

genai.configure(api_key="AIzaSyBu-8M2kcr_umaIS8zdjHavmVnde5tQCQ0")

model = genai.GenerativeModel("models/gemini-flash-lite-latest")

response = model.generate_content(
    "I have fever and headache. Give basic health guidance."
)

print(response.text)
