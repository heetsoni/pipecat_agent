import pyaudio

def main():
    p = pyaudio.PyAudio()
    
    print("\n=== AUDIO INPUT DEVICES ===")
    print(f"{'Index':<8} {'Name':<50} {'Channels':<10} {'Sample Rate':<12}")
    print("-" * 80)
    
    for i in range(p.get_device_count()):
        info = p.get_device_info_by_index(i)
        if info['maxInputChannels'] > 0:
            print(f"{i:<8} {info['name']:<50} {info['maxInputChannels']:<10} {int(info['defaultSampleRate']):<12}")
    
    print("\n=== AUDIO OUTPUT DEVICES ===")
    print(f"{'Index':<8} {'Name':<50} {'Channels':<10} {'Sample Rate':<12}")
    print("-" * 80)
    
    for i in range(p.get_device_count()):
        info = p.get_device_info_by_index(i)
        if info['maxOutputChannels'] > 0:
            print(f"{i:<8} {info['name']:<50} {info['maxOutputChannels']:<10} {int(info['defaultSampleRate']):<12}")
    
    print("\n=== DEFAULT DEVICES ===")
    try:
        default_input = p.get_default_input_device_info()
        print(f"Default Input:  Index {default_input['index']} - {default_input['name']}")
    except:
        print("Default Input:  Not available")
    
    try:
        default_output = p.get_default_output_device_info()
        print(f"Default Output: Index {default_output['index']} - {default_output['name']}")
    except:
        print("Default Output: Not available")
    
    p.terminate()

if __name__ == "__main__":
    main()
