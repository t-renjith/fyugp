export default function (eleventyConfig) {
  eleventyConfig.addPassthroughCopy("site/styles.css");

  eleventyConfig.addFilter("json", (value) => JSON.stringify(value));

  return {
    dir: {
      input: "site",
      output: "_site"
    }
  };
}
