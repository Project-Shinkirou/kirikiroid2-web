#include <zlib.h>
#include <string.h>
#include <stdio.h>
int main(void){
  const unsigned char src[]="ShinkiEMU-KiriKiri-ZLIB";
  unsigned char compressed[128], output[128];
  uLongf len=sizeof(compressed), n=sizeof(output);
  if(compress(compressed,&len,src,sizeof(src)) || uncompress(output,&n,compressed,len)
      || n!=sizeof(src) || memcmp(src,output,n)) return 1;
  printf("zlib %s roundtrip %lu\n", zlibVersion(), n);
  return 0;
}
