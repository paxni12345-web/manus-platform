package agentsdk
import "testing"
func TestConfigTest(t *testing.T) { if SdkVersion == "" { t.Fatal("empty version") } }
