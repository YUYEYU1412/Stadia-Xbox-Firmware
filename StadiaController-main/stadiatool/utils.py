def get_file(file):
    with open(file, 'rb') as f:
        return f.read()

def get_data_file(file):
    import os
    return get_file(os.path.join(os.path.dirname(os.path.abspath(__file__)), 'data', file))
