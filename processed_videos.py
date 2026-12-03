#converts the vedio to mp3
import os
import subprocess
file = os.listdir("video")
print(file)
for v in file:
    tutorial_number = v.split(".")[1].split("_")[0]
    
    v_name = v.split(".")[0]
    print(tutorial_number, v_name)
    subprocess.run(["ffmpeg", "-i", f"video/{v}", f"audio/{tutorial_number}_{v_name}.mp3"])