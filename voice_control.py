import speech_recognition as sr
from easyworship_control import send_to_easyworship 

def listen_for_scripture():
    recognizer = sr.Recognizer()
    last_book_and_chapter = ""
    
    with sr.Microphone() as source:
        print("Adjusting microphone... Please keep quiet for 2 seconds.")
        recognizer.adjust_for_ambient_noise(source, duration=2)
        print("\n=== READY! Speak a scripture ===")

        while True:
            try:
                audio = recognizer.listen(source)
                
                # We tell Google to strictly use US English for better Biblical name recognition
                spoken_text = recognizer.recognize_google(audio, language="en-US")
                print(f"\n[Microphone Heard]: '{spoken_text}'")

                # 1. Clean the text (force lowercase, remove filler words)
                clean_text = spoken_text.lower()
                for word in ["chapter", "verse", "number"]:
                    clean_text = clean_text.replace(word, "")
                
                # 2. Fix spoken ranges
                clean_text = clean_text.replace(" to ", "-").replace(" through ", "-").strip()
                
                # 3. Check if the user ONLY said numbers (meaning it's a verse continuation)
                test_numbers = clean_text.replace("-", "").replace(" ", "")
                
                if test_numbers.isdigit() and last_book_and_chapter != "":
                    # Strict verse continuation
                    final_search = f"{last_book_and_chapter}:{clean_text}"
                    print(f"[Action]: Using memory. Sending -> '{final_search}'")
                    send_to_easyworship(final_search)
                
                elif not test_numbers.isdigit():
                    # It's a brand new scripture (contains words like "Matthew")
                    parts = clean_text.split()
                    
                    # Ensure there is actually a verse number at the end
                    if len(parts) >= 2 and parts[-1].replace("-", "").isdigit():
                        verse_part = parts[-1]
                        book_and_chapter = " ".join(parts[:-1])
                        
                        last_book_and_chapter = book_and_chapter
                        final_search = f"{book_and_chapter}:{verse_part}"
                        
                        print(f"[Action]: New Scripture. Sending -> '{final_search}'")
                        send_to_easyworship(final_search)
                    else:
                        # They just said a book name without a verse
                        print(f"[Action]: No verse detected. Sending raw text -> '{clean_text}'")
                        send_to_easyworship(clean_text)

            except sr.UnknownValueError:
                print("[Error]: Could not understand the audio. Please speak clearly.")
            except sr.RequestError as e:
                print(f"[Error]: Internet connection issue; {e}")
            except Exception as e:
                print(f"[Error]: {e}")

if __name__ == "__main__":
    listen_for_scripture()