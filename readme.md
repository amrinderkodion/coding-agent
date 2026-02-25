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


