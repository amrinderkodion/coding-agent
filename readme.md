Enhanced and Debugged Terminal system
   Logic detects and manages "forever-running" commands like dev servers to prevent workflow freezing.
Enhanced and Debugged Workflow system
   Workflow steps now include an output property to store terminal results for future context.
Enhanced and Debugged Image Analyse system 
   Added Image analysis fallback system which analyzes images for text-only models before starting the main workflow plan.




Permanently using vision tool is not a good idea as gemini can handle images. I also want to show open-router models based on the user filter criteria dynamically. Filter criteria can be free models or vision capable etc. User can also ask for models appropriate for prompt, which can be found out by feeding prompt to some open router default model or gemini, user can also choose from gemini or open-router(default) for this asking. 

Let me know if you understood and dont generate anything.




add internet search tool to the agent
add openrouter models to the agent
add image analysis model to the agent

uvicorn server:app --reload `
   --reload-dir tools `
   --reload-dir llm `
   --reload-dir agent-ui `
    --port 8001


