# 📊 PPTX Maker

**Turn a single HTML file into a real PowerPoint presentation (`.pptx`) with native editable text boxes, LaTeX equations, entrance animations, and slide transitions.**

🌐 **Live Demo:** [pptx-maker-all.vercel.app](https://pptx-maker-all.vercel.app)

---

## ✨ Features

- **HTML to Native PPTX:** Converts HTML slides (rendered at `1280x720 px`) directly into genuine PowerPoint files with editable text boxes, shapes, and images—not static screenshots.
- **Built-in AI Prompt Builder:** Generates tailored prompts for AI assistants (such as Claude) based on your slide plan, preferred language, theme colors, animations, and slide transitions.
- **LaTeX Equation Support:** Renders math equations (`data-type="eq"`) cleanly into your slides.
- **Customizable Animations & Transitions:** Control element entrance animations (`fade`, `appear`, duration, delay, trigger order) and global slide transitions (`Fade`, direction, duration, auto-advance).
- **Privacy-First Architecture:** Your files stay in your browser—only layout data is processed to generate the presentation.
- **Flexible Input:** Upload an `.html` file directly (with optional local images) or simply paste your HTML code using the **Paste Code** feature.

---

## 🚀 How It Works

### Step 1: Generate Slide Code (Using Prompt Builder)
1. Open the **Prompt Builder** tab on the web app.
2. Describe your presentation deck (number of slides and content per slide), choose your **Language**, **Style/Theme**, **Slide Transition**, and **Element Animation**.
3. Click **Copy prompt**.
4. Go to [claude.ai](https://claude.ai) (or your preferred AI), start a new chat, and paste the prompt *(attach a reference `.pptx` if you want to match an existing style)*.
5. Copy the generated HTML code block from the AI's response.

### Step 2: Convert to `.pptx`
1. Return to **PPTX Maker** and switch to the **Convert** tab.
2. Click **Paste Code** to insert your HTML, or upload your `.html` file (along with any referenced image files).
3. Fine-tune global **Element Animation** and **Slide Transition** settings if needed.
4. Click **Create PPTX** to download your ready-to-use PowerPoint presentation!

---

## 🛠️ Tech Stack

- **Frontend:** HTML5, CSS3, JavaScript (Browser-based DOM & bounding-box layout extraction)
- **Deployment:** Vercel

---

## 👨‍💻 Author

**Md. Imran Ali**  
Department of Computer Science and Engineering (CSE)  
University of Rajshahi, Bangladesh

---

## 📄 License

This project is open-source and available under the [MIT License](LICENSE).
