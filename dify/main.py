from dify_plugin import DifyPluginEnv, Plugin

# A crawl waits until its last page is read.
plugin = Plugin(DifyPluginEnv(MAX_REQUEST_TIMEOUT=600))

if __name__ == "__main__":
    plugin.run()
